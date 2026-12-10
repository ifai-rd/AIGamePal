"""把“图片变 3D”工具（混元 3D、Tripo、Meshy……）生成的模型，自动精修成能放进游戏的宠物。

不用打开 Blender 界面，一条命令跑完：
    blender -b -P tools/blender/pet_prep.py -- 输入模型 输出.glb [选项]

它会按顺序做这些事（每一步都会在终端里说一声）：
  1. 读模型：.glb / .gltf / .fbx / .obj / .stl / .ply 都行
  2. 清理：焊接重复的点、删掉漂浮的小碎片、修正反了的面
  3. 减面：降到指定的三角形数量（默认 6000，正好是游戏内导入的上限；做 UE 精品版可以给 30000）
  4. 摆正：按 --yaw 转身，缩放到 --height 指定的高度（厘米），把中心放到原点
  5. 翅膀：模型自己没有翅膀时，给它在背上加一对半透明小翅膀（名字叫 Wing_L / Wing_R，游戏里会扇）
  6. 骨骼（--rig）：自动放根骨、身体、头、尾巴、两只翅膀的骨骼，自动刷权重，
     再做三段动作：Idle（悬浮呼吸）、Flap（扇翅膀）、Happy（开心蹦一下）
  7. 导出：.glb（游戏内导入用），加 --fbx 再导出一份 .fbx（进 UE 打包用）
  8. 预览（--preview 图片.png）：正面、侧面、背面斜 45° 三张拼一张，给人或 AI 检查

常用选项：
  --height 35        宠物在游戏里多高（厘米）。阿萤大约 30
  --faces 6000       目标三角形数量
  --yaw 0            模型脸没朝前时，绕竖轴转多少度（90 / 180 / 270）
  --wings auto       auto = 没翅膀就加；add = 一定加；none = 不加
  --wing-color 0.6,0.9,1.0,0.55   翅膀颜色（RGB + 透明度，0~1）
  --rig              绑骨骼、做动作
  --fbx 输出.fbx     同时导出 FBX（UE 用）
  --preview 图.png   出预览图
  --tail auto        auto = 自动找尾巴；none = 不找

朝向约定（和 Blender 的“前视图”一致）：脸朝 -Y，头顶朝 +Z。导出 glb 后进游戏就是脸朝前。
"""
import math
import sys
import time

import bpy
import bmesh
from mathutils import Matrix, Vector

T0 = time.time()


def say(msg):
    print(f"[精修 {time.time() - T0:5.1f}s] {msg}", flush=True)


# ---------------------------------------------------------------- 参数
argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else sys.argv[1:]
opts = {"height": "35", "faces": "6000", "yaw": "0", "wings": "auto", "wing-color": "0.62,0.9,1.0,0.55",
        "rig": False, "fbx": "", "preview": "", "tail": "auto"}
pos = []
i = 0
while i < len(argv):
    a = argv[i]
    if a.startswith("--"):
        k = a[2:]
        if k == "rig":
            opts["rig"] = True
        else:
            opts[k] = argv[i + 1]
            i += 1
    else:
        pos.append(a)
    i += 1
if len(pos) < 2:
    sys.exit("用法：blender -b -P pet_prep.py -- 输入模型 输出.glb [--height 35] [--faces 6000] [--rig] [--fbx 输出.fbx] [--preview 图.png]")
SRC, DST = pos[0], pos[1]
HEIGHT = float(opts["height"]) / 100.0  # Blender 里用米
FACES = int(float(opts["faces"]))

# ---------------------------------------------------------------- 1. 读模型
bpy.ops.wm.read_factory_settings(use_empty=True)
ext = SRC.rsplit(".", 1)[-1].lower()
importers = {
    "glb": lambda p: bpy.ops.import_scene.gltf(filepath=p),
    "gltf": lambda p: bpy.ops.import_scene.gltf(filepath=p),
    "vrm": lambda p: bpy.ops.import_scene.gltf(filepath=p),
    "fbx": lambda p: bpy.ops.import_scene.fbx(filepath=p),
    "obj": lambda p: bpy.ops.wm.obj_import(filepath=p),
    "stl": lambda p: bpy.ops.wm.stl_import(filepath=p),
    "ply": lambda p: bpy.ops.wm.ply_import(filepath=p),
}
if ext not in importers:
    sys.exit(f"不认识的格式 .{ext}，支持：{', '.join(importers)}")
importers[ext](SRC)

# 原来的骨骼、灯光、相机都不要（AI 生成的模型一般没有；有也是乱的，后面重新绑）
for o in list(bpy.data.objects):
    if o.type != "MESH":
        bpy.data.objects.remove(o, do_unlink=True)
meshes = [o for o in bpy.data.objects if o.type == "MESH"]
if not meshes:
    sys.exit("模型里没有网格")
for o in meshes:
    for m in list(o.modifiers):
        if m.type == "ARMATURE":
            o.modifiers.remove(m)
    o.vertex_groups.clear()
    o.parent = None if o.parent is None else o.parent
say(f"读入 {SRC}：{len(meshes)} 个网格，共 {sum(len(o.data.polygons) for o in meshes)} 个面")


def is_wing(name):
    n = name.lower()
    return "wing" in n or "翅" in n or "翼" in n


def select_only(objs, active=None):
    bpy.ops.object.select_all(action="DESELECT")
    for o in objs:
        o.select_set(True)
    bpy.context.view_layer.objects.active = active or objs[0]


# 应用所有变换，翅膀以外的合成一块“身体”
select_only(meshes)
bpy.ops.object.parent_clear(type="CLEAR_KEEP_TRANSFORM")
bpy.ops.object.transform_apply(location=True, rotation=True, scale=True)
wings = [o for o in meshes if is_wing(o.name)]
body_parts = [o for o in meshes if o not in wings]
if not body_parts:
    body_parts, wings = wings, []
select_only(body_parts)
if len(body_parts) > 1:
    bpy.ops.object.join()
body = bpy.context.view_layer.objects.active
body.name = body.data.name = "Body"

# ---------------------------------------------------------------- 2. 清理
size = max(body.dimensions) or 1.0
bm = bmesh.new()
bm.from_mesh(body.data)
before_v = len(bm.verts)
bmesh.ops.remove_doubles(bm, verts=bm.verts, dist=size * 1e-4)
# 漂浮碎片：面数不到最大一块 1% 的独立小块都删掉
bm.faces.ensure_lookup_table()
seen, islands = set(), []
for f in bm.faces:
    if f.index in seen:
        continue
    stack, isl = [f], []
    seen.add(f.index)
    while stack:
        cur = stack.pop()
        isl.append(cur)
        for e in cur.edges:
            for nf in e.link_faces:
                if nf.index not in seen:
                    seen.add(nf.index)
                    stack.append(nf)
    islands.append(isl)
islands.sort(key=len, reverse=True)
junk = [f for isl in islands[1:] if len(isl) < 0.01 * len(islands[0]) for f in isl]
if junk:
    bmesh.ops.delete(bm, geom=junk, context="FACES")
    loose = [v for v in bm.verts if not v.link_faces]
    bmesh.ops.delete(bm, geom=loose, context="VERTS")
bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
bm.to_mesh(body.data)
bm.free()
body.data.update()
say(f"清理：焊接重复点（{before_v} → {len(body.data.vertices)} 个顶点），删掉 {len(junk)} 个漂浮碎片面，法线已朝外")

# ---------------------------------------------------------------- 3. 减面


def tri_count(o):
    return sum(len(p.vertices) - 2 for p in o.data.polygons)


wing_tris = sum(tri_count(w) for w in wings)
target = max(500, FACES - wing_tris - (760 if opts["wings"] != "none" else 0))
cur = tri_count(body)
if cur > target:
    select_only([body])
    mod = body.modifiers.new("decimate", "DECIMATE")
    mod.ratio = target / cur
    mod.use_collapse_triangulate = True
    bpy.ops.object.modifier_apply(modifier="decimate")
    say(f"减面：{cur} → {tri_count(body)} 个三角形")
else:
    say(f"减面：只有 {cur} 个三角形，不用减")
for p in body.data.polygons:
    p.use_smooth = True

# ---------------------------------------------------------------- 4. 摆正、缩放、居中
allobjs = [body] + wings
yaw = math.radians(float(opts["yaw"]))
if yaw:
    R = Matrix.Rotation(yaw, 4, "Z")
    for o in allobjs:
        o.data.transform(R)


def bounds(objs):
    lo = Vector((1e9, 1e9, 1e9))
    hi = -lo
    for o in objs:
        for v in o.data.vertices:
            c = o.matrix_world @ v.co
            lo = Vector(map(min, lo, c))
            hi = Vector(map(max, hi, c))
    return lo, hi


lo, hi = bounds(allobjs)
h = (hi.z - lo.z) or 1.0
s = HEIGHT / h
center = (lo + hi) / 2
M = Matrix.Scale(s, 4) @ Matrix.Translation(-center)
for o in allobjs:
    o.data.transform(M)
    o.data.update()
lo, hi = bounds(allobjs)
dim = hi - lo
say(f"摆正：转身 {opts['yaw']}°，缩放到 {HEIGHT * 100:.0f} cm 高（宽 {dim.x * 100:.0f} × 长 {dim.y * 100:.0f} cm），中心放到原点")

# ---------------------------------------------------------------- 5. 翅膀


def make_wing(side, color):
    """一片半透明的小翅膀：压扁的水滴形，从背上往外、往后斜伸出去。side=+1 是宠物自己的左边（+X）。"""
    bm = bmesh.new()
    bmesh.ops.create_uvsphere(bm, u_segments=20, v_segments=10, radius=1.0)
    for v in bm.verts:
        x, y, z = v.co
        # 水滴形：靠近身体那头窄
        w = 0.55 + 0.45 * (x + 1) / 2
        v.co = Vector((x * 0.5 + 0.5, y * 0.05, z * 0.32 * w))
    me = bpy.data.meshes.new(f"Wing_{'L' if side > 0 else 'R'}")
    bm.to_mesh(me)
    bm.free()
    o = bpy.data.objects.new(me.name, me)
    bpy.context.collection.objects.link(o)
    L = dim.z * 0.55
    o.data.transform(Matrix.Scale(L, 4))
    # 翅根贴在背上偏上的位置
    root = Vector((side * dim.x * 0.12, hi.y - dim.y * 0.3, lo.z + dim.z * 0.62))
    rot = Matrix.Rotation(math.radians(-28), 4, "Z") if side > 0 else Matrix.Rotation(math.radians(28), 4, "Z")
    tilt = Matrix.Rotation(math.radians(25 * side), 4, "Y")
    mirror = Matrix.Scale(-1, 4, Vector((1, 0, 0))) if side < 0 else Matrix.Identity(4)
    o.data.transform(Matrix.Translation(root) @ rot @ tilt @ mirror)
    if side < 0:
        o.data.flip_normals()
    mat = bpy.data.materials.get("WingMat") or bpy.data.materials.new("WingMat")
    mat.use_nodes = True
    b = mat.node_tree.nodes["Principled BSDF"]
    b.inputs["Base Color"].default_value = (*color[:3], 1.0)
    b.inputs["Alpha"].default_value = color[3] if len(color) > 3 else 0.6
    b.inputs["Emission Color"].default_value = (*color[:3], 1.0)
    b.inputs["Emission Strength"].default_value = 0.3
    try:
        mat.surface_render_method = "BLENDED"
    except AttributeError:
        mat.blend_method = "BLEND"
    o.data.materials.append(mat)
    for p in o.data.polygons:
        p.use_smooth = True
    return o


add = opts["wings"] == "add" or (opts["wings"] == "auto" and not wings)
if add:
    col = [float(x) for x in opts["wing-color"].split(",")]
    wings = [make_wing(+1, col), make_wing(-1, col)]
    say("翅膀：模型没有翅膀，在背上加了一对（Wing_L / Wing_R）")
else:
    for w in wings:
        c = sum((v.co for v in w.data.vertices), Vector()) / max(1, len(w.data.vertices))
        w.name = "Wing_L" if c.x > 0 else "Wing_R"
    say(f"翅膀：用模型自带的 {len(wings)} 片" if wings else "翅膀：不加")

# ---------------------------------------------------------------- 6. 骨骼和动作
arm = None
if opts["rig"]:
    vs = [body.matrix_world @ v.co for v in body.data.vertices]
    zs = sorted(v.z for v in vs)
    H = hi.z - lo.z
    # 头：最上面 40% 的顶点的中心；脖子高度取在头和身体之间
    top = [v for v in vs if v.z > lo.z + H * 0.6]
    head_c = sum(top, Vector()) / max(1, len(top))
    neck_z = lo.z + H * 0.55
    # 尾巴：身体后面（+Y）远远伸出去的那部分
    tail_vs = [v for v in vs if v.y > hi.y - dim.y * 0.3 and v.z > lo.z + H * 0.15] if opts["tail"] != "none" else []
    has_tail = len(tail_vs) > len(vs) * 0.02 and dim.y > dim.x * 0.9
    tail_root = Vector((0, hi.y - dim.y * 0.32, lo.z + H * 0.3))
    tail_tip = max(tail_vs, key=lambda v: (v - tail_root).length) if has_tail else None

    ad = bpy.data.armatures.new("PetRig")
    arm = bpy.data.objects.new("PetRig", ad)
    bpy.context.collection.objects.link(arm)
    select_only([arm])
    bpy.ops.object.mode_set(mode="EDIT")
    eb = ad.edit_bones

    def bone(name, head, tail, parent=None):
        b = eb.new(name)
        b.head, b.tail = head, tail
        if parent:
            b.parent = eb[parent]
        return b

    bone("root", Vector((0, 0, lo.z)), Vector((0, 0, lo.z + H * 0.15)))
    bone("body", Vector((0, 0, lo.z + H * 0.2)), Vector((0, 0, neck_z)), "root")
    bone("head", Vector((0, head_c.y * 0.5, neck_z)), Vector((0, head_c.y, hi.z)), "body")
    if has_tail:
        mid = tail_root.lerp(tail_tip, 0.5)
        bone("tail_1", tail_root, mid, "body")
        bone("tail_2", mid, tail_tip, "tail_1")
    for w in wings:
        wv = [w.matrix_world @ v.co for v in w.data.vertices]
        root = min(wv, key=lambda v: abs(v.x))
        tipv = max(wv, key=lambda v: abs(v.x))
        bone(w.name.lower(), root, tipv, "body")
    bpy.ops.object.mode_set(mode="OBJECT")

    # 权重：按高度在脖子附近平滑过渡；尾巴按离尾根的距离；翅膀整片跟翅膀骨
    def smooth(a, b, x):
        t = max(0.0, min(1.0, (x - a) / (b - a)))
        return t * t * (3 - 2 * t)

    groups = {n: body.vertex_groups.new(name=n) for n in ["body", "head"] + (["tail_1", "tail_2"] if has_tail else [])}
    blend = H * 0.08
    for v in body.data.vertices:
        c = body.matrix_world @ v.co
        wh = smooth(neck_z - blend, neck_z + blend, c.z) if c.y < hi.y - dim.y * 0.3 else 0.0
        wt1 = wt2 = 0.0
        if has_tail:
            behind = smooth(tail_root.y - dim.y * 0.05, tail_root.y + dim.y * 0.05, c.y) * smooth(lo.z + H * 0.12, lo.z + H * 0.2, c.z)
            along = (c - tail_root).dot((tail_tip - tail_root).normalized()) / max(1e-6, (tail_tip - tail_root).length)
            wt2 = behind * smooth(0.35, 0.65, along)
            wt1 = behind - wt2
            wh *= 1 - behind
        wb = max(0.0, 1 - wh - wt1 - wt2)
        for name, wv in (("body", wb), ("head", wh), ("tail_1", wt1), ("tail_2", wt2)):
            if wv > 0.001 and name in groups:
                groups[name].add([v.index], wv, "REPLACE")
    for w in wings:
        g = w.vertex_groups.new(name=w.name.lower())
        g.add([v.index for v in w.data.vertices], 1.0, "REPLACE")
    for o in [body] + wings:
        o.parent = arm
        m = o.modifiers.new("Armature", "ARMATURE")
        m.object = arm

    # 动作：24 帧/秒
    scene = bpy.context.scene
    scene.render.fps = 24
    arm.animation_data_create()
    pb = arm.pose.bones
    for b in pb:
        b.rotation_mode = "XYZ"

    def keyframes(action_name, frames, fn):
        act = bpy.data.actions.new(action_name)
        act.use_fake_user = True
        arm.animation_data.action = act
        for f in range(frames + 1):
            t = f / frames
            for b in pb:
                b.location = (0, 0, 0)
                b.rotation_euler = (0, 0, 0)
            fn(t)
            for b in pb:
                b.keyframe_insert("location", frame=f)
                b.keyframe_insert("rotation_euler", frame=f)
        track = arm.animation_data.nla_tracks.new()
        track.name = action_name
        track.strips.new(action_name, 0, act)
        arm.animation_data.action = None
        return act

    TAU = 2 * math.pi
    wing_names = [w.name.lower() for w in wings]

    def flap(t, amp, speed=1):
        for n in wing_names:
            sgn = 1 if n.endswith("_l") else -1
            pb[n].rotation_euler = (0, math.radians(amp) * math.sin(TAU * t * speed) * sgn, 0)

    def idle(t):
        pb["root"].location = (0, 0.06 * H * math.sin(TAU * t), 0)  # 骨骼本地 Y = 朝上
        pb["head"].rotation_euler = (0, 0, math.radians(6) * math.sin(TAU * t))
        if has_tail:
            pb["tail_1"].rotation_euler = (0, 0, math.radians(12) * math.sin(TAU * t))
            pb["tail_2"].rotation_euler = (0, 0, math.radians(18) * math.sin(TAU * t - 0.8))
        flap(t, 18, 2)

    def wingflap(t):
        flap(t, 45, 1)
        pb["root"].location = (0, 0.03 * H * math.sin(TAU * t * 2), 0)

    def happy(t):
        pb["root"].location = (0, 0.25 * H * abs(math.sin(TAU * t * 2)) * (1 - t), 0)
        pb["head"].rotation_euler = (0, 0, math.radians(14) * math.sin(TAU * t * 3))
        if has_tail:
            pb["tail_1"].rotation_euler = (0, 0, math.radians(25) * math.sin(TAU * t * 4))
        flap(t, 50, 3)

    keyframes("Idle", 48, idle)
    keyframes("Flap", 12, wingflap)
    keyframes("Happy", 36, happy)
    arm.animation_data.action = bpy.data.actions["Idle"]
    say(f"骨骼：root/body/head{'/tail_1/tail_2' if has_tail else ''}{''.join('/' + n for n in wing_names)}，动作 Idle、Flap、Happy")

# ---------------------------------------------------------------- 7. 导出
objs = [body] + wings + ([arm] if arm else [])
select_only(objs, arm or body)
bpy.ops.export_scene.gltf(filepath=DST, export_format="GLB", use_selection=True, export_apply=not arm,
                          export_animations=bool(arm), export_animation_mode="NLA_TRACKS" if arm else "ACTIONS")
tris = sum(tri_count(o) for o in [body] + wings)
say(f"导出 {DST}：{tris} 个三角形")
if opts["fbx"]:
    bpy.ops.export_scene.fbx(filepath=opts["fbx"], use_selection=True, apply_scale_options="FBX_SCALE_UNITS",
                             axis_forward="-Y", axis_up="Z", add_leaf_bones=False, bake_anim=bool(arm),
                             bake_anim_use_nla_strips=bool(arm), bake_anim_use_all_actions=False,
                             mesh_smooth_type="FACE", path_mode="COPY", embed_textures=True)
    say(f"导出 {opts['fbx']}（给 UE 用）")

# ---------------------------------------------------------------- 8. 预览图
if opts["preview"]:
    scene = bpy.context.scene
    if arm:
        arm.animation_data.action = None
        for t in arm.animation_data.nla_tracks:
            t.mute = True
    scene.render.engine = "CYCLES"
    scene.cycles.device = "CPU"
    scene.cycles.samples = 48
    scene.cycles.use_denoising = False
    scene.view_settings.view_transform = "Standard"
    scene.render.resolution_x = scene.render.resolution_y = 420
    scene.render.film_transparent = False
    world = bpy.data.worlds.new("w")
    world.use_nodes = True
    world.node_tree.nodes["Background"].inputs["Color"].default_value = (0.13, 0.14, 0.17, 1)
    world.node_tree.nodes["Background"].inputs["Strength"].default_value = 0.7
    scene.world = world
    sun = bpy.data.objects.new("sun", bpy.data.lights.new("sun", "SUN"))
    sun.data.energy = 2.2
    sun.rotation_euler = (math.radians(40), math.radians(-20), math.radians(-30))
    bpy.context.collection.objects.link(sun)
    cam = bpy.data.objects.new("cam", bpy.data.cameras.new("cam"))
    cam.data.type = "ORTHO"
    cam.data.ortho_scale = max(dim) * 1.35
    bpy.context.collection.objects.link(cam)
    scene.camera = cam
    shots = []
    for i, (name, az) in enumerate((("正面", 0), ("侧面", 90), ("背后斜 45°", 135))):
        a = math.radians(az)
        d = max(dim) * 3
        cam.location = (d * math.sin(a), -d * math.cos(a), d * 0.25)
        cam.rotation_euler = (math.radians(90 - math.degrees(math.atan2(0.25, 1))), 0, a)
        path = opts["preview"].rsplit(".", 1)[0] + f"_{i}.png"
        scene.render.filepath = path
        bpy.ops.render.render(write_still=True)
        shots.append(path)
    # 三张拼成一张（不用额外装库：用 Blender 自带的图片读写）
    imgs = [bpy.data.images.load(p) for p in shots]
    w, hgt = imgs[0].size
    big = bpy.data.images.new("preview", w * len(imgs), hgt)
    px = [0.0] * (w * len(imgs) * hgt * 4)
    for k, im in enumerate(imgs):
        src = list(im.pixels)
        for row in range(hgt):
            s0 = row * w * 4
            d0 = (row * w * len(imgs) + k * w) * 4
            px[d0:d0 + w * 4] = src[s0:s0 + w * 4]
    big.pixels = px
    big.filepath_raw = opts["preview"]
    big.file_format = "PNG"
    big.save()
    import os
    for p in shots:
        os.remove(p)
    say(f"预览图 {opts['preview']}（左：正面，中：侧面，右：背后斜 45°）")

say("完成")
