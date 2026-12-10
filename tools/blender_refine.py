"""用 Blender 命令行精修 3D 模型（不用开界面），给 AI 助手一步步调用。

    blender -b -P tools/blender_refine.py -- 输入 输出 [操作...]

输入：.glb .gltf .obj .fbx .blend（.blend 用 `blender -b 文件.blend -P ... -- - 输出 ...`）
输出：.glb（给“换模型”导入）/ .obj / .fbx（给 UE）；按扩展名决定。写 `-` 只看不存。

操作按下面的固定顺序执行（和命令行里写的顺序无关）：
  --up AXIS            原模型哪个轴朝上：y（默认，glTF 标准）/ z / -y / -z / x / -x。模型“躺着”就改这个
  --yaw DEG            绕竖轴转多少度（正面朝向不对时用，90/180/270）
  --clean              删重复点、删很小的碎块、补小洞、统一法线朝外
  --keep-largest       只留最大的一块（AI 生成常带漂浮的碎片）
  --smooth N           平滑 N 轮，去掉 AI 生成的坑坑洼洼（2~5 合适）
  --faces N            减面到 N 个三角形以内
  --cut NAME:条件       把满足条件的面拆成单独部件 NAME，可写多次。
                       条件用归一化坐标（包围盒中心 0，边缘 ±1）：x 右 / y 前 / z 上，
                       例：--cut "Wing_L:x<-0.45,z>-0.2"  --cut "Wing_R:x>0.45,z>-0.2"
  --rename OLD=NEW     部件改名，可写多次（名字带 wing 和 L/R 的部件在游戏里会扇动）
  --bake-colors        把贴图颜色烘到顶点色（运行时导入只认颜色，烘完能看到游戏里大概的样子）
  --palette N          颜色合并成 N 种（运行时导入最多 8 种）
  --color NAME=R,G,B   把某个部件整体改成一种颜色（0~1 或 0~255）
  --tint R,G,B         全部颜色乘上这个颜色（整体偏暖/偏冷）
  --size CM            最长边缩放到多少厘米（默认 30），并把底部中心放到原点
  --add-wings auto     模型自己没翅膀时，在背上加一对小翅膀 Wing_L / Wing_R（游戏里会扇）。
                       翅膀和身体长在一起的模型别用它，改用 --cut 拆出原来的翅膀。
                       也可以写颜色：--add-wings 0.6,0.9,1.0（RGB，0~1 或 0~255）
  --rig                绑骨骼（root/body/head/尾巴两节/两只翅膀，自动刷权重）并做三段动作：
                       Idle 悬浮呼吸、Flap 扇翅膀、Happy 开心蹦一下。只对 UE 精致版有用（导出 .fbx / .glb 都带）
  --info               打印部件、面数、尺寸、贴图/颜色情况（JSON，一行，以 INFO 开头）
  --preview PNG        渲染正面、侧面、斜 45° 三张检查图：PNG_front.png / _side.png / _34.png

例：AI 生成的猫，躺着、太细、带碎片，翅膀长在身体上：
  blender -b -P tools/blender_refine.py -- cat.glb cat_fixed.glb --up z --keep-largest --smooth 2
      --faces 20000 --cut "Wing_L:x<-0.5,z>0" --cut "Wing_R:x>0.5,z>0" --bake-colors --palette 8
      --size 30 --info --preview check
"""
import json
import math
import os
import sys
from pathlib import Path

import bpy  # 先 bpy 再 bmesh（pip 装的 bpy 模块要求这个顺序）
import bmesh
import numpy as np
from mathutils import Matrix, Vector

# ------------------------------------------------------------------ 参数
argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
if len(argv) < 2:
    sys.exit(__doc__)
# 先转成绝对路径：后台模式下 Blender 会把相对路径当成“相对 .blend 文件”，没打开 .blend 时会落到盘符根目录
SRC, DST = os.path.abspath(argv[0]), os.path.abspath(argv[1])
OPT = {"cut": [], "rename": [], "color": []}
i = 2
while i < len(argv):
    a = argv[i]
    k = a.lstrip("-").replace("-", "_")
    if a in ("--clean", "--keep-largest", "--bake-colors", "--info", "--rig"):
        OPT[k] = True
        i += 1
    elif k in ("cut", "rename", "color"):
        OPT[k].append(argv[i + 1])
        i += 2
    else:
        OPT[k] = argv[i + 1]
        i += 2


def say(*a):
    print("[refine]", *a, flush=True)


# ------------------------------------------------------------------ 导入
if SRC != "-":
    bpy.ops.wm.read_factory_settings(use_empty=True)
    ext = SRC.rsplit(".", 1)[-1].lower()
    imp = {"glb": bpy.ops.import_scene.gltf, "gltf": bpy.ops.import_scene.gltf, "obj": bpy.ops.wm.obj_import,
           "fbx": bpy.ops.import_scene.fbx}.get(ext)
    if not imp:
        sys.exit(f"不认识的格式：{ext}（.pmx/.vrm 需要插件，换个模型或先转成 glb）")
    imp(filepath=SRC)


def meshes():
    return [o for o in bpy.context.scene.objects if o.type == "MESH"]


def select(objs, active=None):
    bpy.ops.object.mode_set(mode="OBJECT") if bpy.context.object and bpy.context.object.mode != "OBJECT" else None
    bpy.ops.object.select_all(action="DESELECT")
    for o in objs:
        o.select_set(True)
    bpy.context.view_layer.objects.active = active or (objs[0] if objs else None)


# 导入器给骨骼显示用的隐藏小球之类，不是模型本身
for o in list(bpy.context.scene.objects):
    if o.type == "MESH" and (o.hide_get() or o.hide_viewport or o.hide_render or not o.visible_get()):
        bpy.data.objects.remove(o, do_unlink=True)
if not meshes():
    sys.exit("模型里没有网格")

# 删掉骨骼和动画：运行时导入不支持，UE 精致版另走一条路
for o in list(bpy.context.scene.objects):
    if o.type in ("ARMATURE", "EMPTY", "CAMERA", "LIGHT"):
        for c in o.children:
            c.parent = None
for o in meshes():
    for m in list(o.modifiers):
        if m.type == "ARMATURE":
            o.modifiers.remove(m)
select(meshes())
bpy.ops.object.parent_clear(type="CLEAR_KEEP_TRANSFORM")
for o in list(bpy.context.scene.objects):
    if o.type != "MESH":
        bpy.data.objects.remove(o, do_unlink=True)
select(meshes())
bpy.ops.object.transform_apply(location=True, rotation=True, scale=True)

# ------------------------------------------------------------------ 朝上 / 朝向
# Blender 里 Z 朝上；glTF 导入时已经把 Y 朝上转成了 Z 朝上。--up 说的是“原模型文件里”哪个轴朝上。
UP_FIX = {  # 在 glTF 已转换的基础上再转多少（绕 X 轴）
    "y": 0, "-y": 180, "z": -90, "-z": 90,
}
up = OPT.get("up", "y")
if SRC.lower().endswith((".obj", ".fbx")) and up == "y":
    pass  # obj/fbx 导入器同样按 Y 朝上转换
rot = Matrix.Identity(4)
if up in UP_FIX and UP_FIX[up]:
    rot = Matrix.Rotation(math.radians(UP_FIX[up]), 4, "X")
elif up in ("x", "-x"):
    rot = Matrix.Rotation(math.radians(90 if up == "x" else -90), 4, "Y")
if "yaw" in OPT:
    rot = Matrix.Rotation(math.radians(float(OPT["yaw"])), 4, "Z") @ rot
for o in meshes():
    o.data.transform(rot)


# ------------------------------------------------------------------ 合并身体（翅膀之类的命名部件保留）
def is_named_part(name):
    n = name.lower()
    return "wing" in n


body = [o for o in meshes() if not is_named_part(o.name)]
if len(body) > 1:
    select(body)
    bpy.ops.object.join()
if body:
    bpy.context.view_layer.objects.active.name = "Body"


def faces_total():
    return sum(len(o.data.polygons) for o in meshes())


# ------------------------------------------------------------------ 清理
def bm_edit(o, fn):
    bm = bmesh.new()
    bm.from_mesh(o.data)
    fn(bm)
    bm.to_mesh(o.data)
    bm.free()
    o.data.update()


if OPT.get("clean") or OPT.get("keep_largest"):
    for o in meshes():
        def clean(bm):
            bmesh.ops.remove_doubles(bm, verts=bm.verts, dist=1e-5)
            # 找连通块
            seen, parts = set(), []
            for f in bm.faces:
                if f.index in seen:
                    continue
                stack, comp = [f], []
                seen.add(f.index)
                while stack:
                    g = stack.pop()
                    comp.append(g)
                    for e in g.edges:
                        for h in e.link_faces:
                            if h.index not in seen:
                                seen.add(h.index)
                                stack.append(h)
                parts.append(comp)
            parts.sort(key=len, reverse=True)
            if parts:
                def diag(p):
                    vs = np.array([v.co[:] for f in p for v in f.verts])
                    return float(np.linalg.norm(vs.max(0) - vs.min(0)))
                whole = diag([f for p in parts for f in p])
                if OPT.get("keep_largest"):
                    drop = parts[1:]
                else:
                    # 碎块 = 又小（不到整体 4%）又少面的块；翅膀、耳朵这种面少但大的块保留
                    drop = [p for p in parts[1:] if diag(p) < 0.04 * whole]
                dead = [f for p in drop for f in p]
                if dead:
                    bmesh.ops.delete(bm, geom=dead, context="FACES")
                    say(f"{o.name}: 删掉 {len(drop)} 个碎块（{len(dead)} 面）")
            if OPT.get("clean"):
                edges = [e for e in bm.edges if e.is_boundary]
                if edges:
                    bmesh.ops.holes_fill(bm, edges=edges, sides=12)
                bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
        bm_edit(o, clean)

if OPT.get("smooth"):
    for o in meshes():
        m = o.modifiers.new("smooth", "LAPLACIANSMOOTH")
        m.iterations = int(OPT["smooth"])
        m.lambda_factor = 0.4
        m.use_volume_preserve = True
        select([o])
        bpy.ops.object.modifier_apply(modifier=m.name)

if OPT.get("faces"):
    target = int(OPT["faces"])
    if OPT.get("add_wings") and not any(is_named_part(o.name) for o in meshes()):
        target = max(500, target - 720)  # 给后面加的一对翅膀（共 720 个三角形）留出余量
    tri = sum(sum(len(p.vertices) - 2 for p in o.data.polygons) for o in meshes())
    if tri > target:
        for o in meshes():
            m = o.modifiers.new("dec", "DECIMATE")
            m.ratio = max(0.01, target / tri)
            select([o])
            bpy.ops.object.modifier_apply(modifier=m.name)
        say(f"减面：{tri} → {sum(sum(len(p.vertices) - 2 for p in o.data.polygons) for o in meshes())} 三角形")


# ------------------------------------------------------------------ 拆部件
def bbox(objs):
    # 用顶点算（bound_box 在改完网格后不会马上更新）
    pts = []
    for o in objs:
        co = np.zeros(len(o.data.vertices) * 3, dtype=np.float64)
        o.data.vertices.foreach_get("co", co)
        co = co.reshape(-1, 3)
        mw = np.array(o.matrix_world)
        pts.append(co @ mw[:3, :3].T + mw[:3, 3])
    pts = np.concatenate(pts) if pts else np.zeros((1, 3))
    return pts.min(0), pts.max(0)


def parse_cond(s):
    conds = []
    for part in s.split(","):
        part = part.strip()
        op = "<" if "<" in part else ">"
        axis, val = part.split(op)
        conds.append((axis.strip(), op, float(val)))
    return conds


for spec in OPT["cut"]:
    name, cond = spec.split(":", 1)
    conds = parse_cond(cond)
    lo, hi = bbox(meshes())
    c, h = (lo + hi) / 2, np.maximum((hi - lo) / 2, 1e-6)
    src = next((o for o in meshes() if o.name.startswith("Body")), meshes()[0])
    select([src])
    bpy.ops.object.mode_set(mode="EDIT")
    bm = bmesh.from_edit_mesh(src.data)
    n = 0
    for f in bm.faces:
        p = np.array(f.calc_center_median())
        q = {"x": (p[0] - c[0]) / h[0], "y": -(p[1] - c[1]) / h[1], "z": (p[2] - c[2]) / h[2]}
        ok = all((q[a] < v) if op == "<" else (q[a] > v) for a, op, v in conds)
        f.select_set(ok)
        n += ok
    bmesh.update_edit_mesh(src.data)
    if n:
        bpy.ops.mesh.separate(type="SELECTED")
    bpy.ops.object.mode_set(mode="OBJECT")
    new = [o for o in meshes() if o.select_get() and o is not src]
    if new:
        new[0].name = name
        say(f"拆出 {name}：{n} 面")
    else:
        say(f"拆 {name}：没有面满足 {cond}")

for spec in OPT["rename"]:
    old, new = spec.split("=", 1)
    o = bpy.data.objects.get(old)
    if o:
        o.name = new
    else:
        say(f"改名：找不到部件 {old}")


# ------------------------------------------------------------------ 颜色
def base_image(o):
    for slot in o.material_slots:
        m = slot.material
        if m and m.node_tree:
            for n in m.node_tree.nodes:
                if n.type == "TEX_IMAGE" and n.image and n.image.size[0] > 0:
                    return n.image
    return None


def base_color_of(m):
    if m and m.node_tree:
        for n in m.node_tree.nodes:
            if n.type == "BSDF_PRINCIPLED":
                return list(n.inputs["Base Color"].default_value)[:3]
    if m:
        return list(m.diffuse_color)[:3]
    return [0.8, 0.8, 0.8]


def base_color(o):
    for slot in o.material_slots:
        m = slot.material
        if m and m.node_tree:
            for n in m.node_tree.nodes:
                if n.type == "BSDF_PRINCIPLED":
                    return list(n.inputs["Base Color"].default_value)[:3]
    return [0.8, 0.8, 0.8]


def color_attr(o):
    me = o.data
    a = me.color_attributes.get("Col") or me.color_attributes.new("Col", "BYTE_COLOR", "CORNER")
    me.color_attributes.active_color = a
    return a


def get_loop_colors(o):
    me = o.data
    if me.color_attributes:
        a = me.color_attributes.active_color or me.color_attributes[0]
        if a.domain == "CORNER":
            arr = np.zeros(len(me.loops) * 4, dtype=np.float32)
            a.data.foreach_get("color", arr)
            return arr.reshape(-1, 4)[:, :3]
        arr = np.zeros(len(me.vertices) * 4, dtype=np.float32)
        a.data.foreach_get("color", arr)
        vi = np.zeros(len(me.loops), dtype=np.int64)
        me.loops.foreach_get("vertex_index", vi)
        return arr.reshape(-1, 4)[vi, :3]
    return None


def set_loop_colors(o, rgb):
    a = color_attr(o)
    arr = np.concatenate([np.clip(rgb, 0, 1), np.ones((len(rgb), 1), np.float32)], 1).astype(np.float32)
    a.data.foreach_set("color", arr.ravel())
    # 材质改成直接显示顶点色，导出 glb 时颜色写进 COLOR_0
    mat = bpy.data.materials.get("VertexColor") or bpy.data.materials.new("VertexColor")
    if not mat.node_tree:
        mat.use_nodes = True
    nt = mat.node_tree
    bsdf = next(n for n in nt.nodes if n.type == "BSDF_PRINCIPLED")
    vc = next((n for n in nt.nodes if n.type == "VERTEX_COLOR"), None) or nt.nodes.new("ShaderNodeVertexColor")
    vc.layer_name = a.name
    nt.links.new(vc.outputs["Color"], bsdf.inputs["Base Color"])
    bsdf.inputs["Roughness"].default_value = 0.7
    o.data.materials.clear()
    o.data.materials.append(mat)


def bake(o):
    me = o.data
    n = len(me.loops)
    img = base_image(o)
    if img is not None and me.uv_layers:
        w, h = img.size
        px = np.array(img.pixels[:], dtype=np.float32).reshape(h, w, img.channels)[..., :3]
        uv = np.zeros(n * 2, dtype=np.float32)
        me.uv_layers.active.data.foreach_get("uv", uv)
        uv = uv.reshape(-1, 2)
        x = np.clip((uv[:, 0] % 1.0) * (w - 1), 0, w - 1).astype(int)
        y = np.clip((uv[:, 1] % 1.0) * (h - 1), 0, h - 1).astype(int)
        rgb = px[y, x]
        if img.colorspace_settings.name == "sRGB":
            rgb = np.where(rgb <= 0.04045, rgb / 12.92, ((rgb + 0.055) / 1.055) ** 2.4)
        # 乘上材质底色（有的模型用底色调色）
        return rgb * np.array(base_color(o))
    existing = get_loop_colors(o)
    if existing is not None:
        return existing
    # 每个面按它自己的材质底色（.obj/.mtl 常见：一个部件多种颜色）
    mats = [base_color_of(slot.material) for slot in o.material_slots] or [base_color(o)]
    mi = np.zeros(len(me.polygons), dtype=np.int64)
    me.polygons.foreach_get("material_index", mi)
    loop_poly = np.repeat(np.arange(len(me.polygons)), [len(p.loop_indices) for p in me.polygons])
    pal = np.array(mats, np.float32)
    return pal[np.clip(mi[loop_poly], 0, len(pal) - 1)]


if OPT.get("bake_colors") or OPT.get("palette") or OPT["color"] or OPT.get("tint"):
    cols = {o.name: bake(o) for o in meshes()}
    for spec in OPT["color"]:
        name, rgb = spec.split("=", 1)
        v = np.array([float(t) for t in rgb.split(",")], np.float32)
        v = v / 255 if v.max() > 1 else v
        if name in cols:
            cols[name][:] = v
        else:
            say(f"改色：找不到部件 {name}")
    if OPT.get("tint"):
        v = np.array([float(t) for t in OPT["tint"].split(",")], np.float32)
        v = v / 255 if v.max() > 1 else v
        for k in cols:
            cols[k] = cols[k] * v
    if OPT.get("palette"):
        k = int(OPT["palette"])
        allc = np.concatenate(list(cols.values()))
        q = np.round(allc * 255).astype(np.int32)
        uniq = np.unique(q, axis=0)
        if len(uniq) <= k:
            cent = uniq.astype(np.float32) / 255
        else:
            # 最远点初始化：小块但显眼的颜色（眼睛、裙子）不会被大面积颜色吞掉
            cent = [allc[0]]
            for _ in range(k - 1):
                d = np.min(((allc[:, None, :] - np.array(cent)[None]) ** 2).sum(-1), 1)
                cent.append(allc[int(np.argmax(d))])
            cent = np.array(cent, np.float32)
            for _ in range(20):
                lab = np.argmin(((allc[:, None, :] - cent[None]) ** 2).sum(-1), 1)
                for j in range(len(cent)):
                    if (lab == j).any():
                        cent[j] = allc[lab == j].mean(0)
        lab = np.argmin(((allc[:, None, :] - cent[None]) ** 2).sum(-1), 1)
        start = 0
        for name in cols:
            n = len(cols[name])
            cols[name] = cent[lab[start:start + n]]
            start += n
        say(f"颜色合并成 {len(cent)} 种")
    for o in meshes():
        set_loop_colors(o, cols[o.name])

# ------------------------------------------------------------------ 尺寸 / 原点
size_cm = float(OPT.get("size", 30))
lo, hi = bbox(meshes())
longest = float(max(hi - lo))
s = (size_cm / 100.0) / max(longest, 1e-6)
piv = Vector(((lo[0] + hi[0]) / 2, (lo[1] + hi[1]) / 2, lo[2]))
for o in meshes():
    o.data.transform(Matrix.Translation(-piv))
    o.data.transform(Matrix.Scale(s, 4))
    o.data.update()

# ------------------------------------------------------------------ 加翅膀（模型自己没翅膀时）
def make_wing(side, rgba, lo, hi):
    """一片小翅膀：压扁的水滴形，从背上往外、往后斜伸出去。side=-1 是 Wing_L（-X），+1 是 Wing_R（+X）。"""
    dim = hi - lo
    bm = bmesh.new()
    bmesh.ops.create_uvsphere(bm, u_segments=20, v_segments=10, radius=1.0)
    for v in bm.verts:
        x, y, z = v.co
        w = 0.55 + 0.45 * (x + 1) / 2  # 靠近身体那头窄
        v.co = Vector((x * 0.5 + 0.5, y * 0.05, z * 0.32 * w))
    name = "Wing_L" if side < 0 else "Wing_R"
    me = bpy.data.meshes.new(name)
    bm.to_mesh(me)
    bm.free()
    o = bpy.data.objects.new(name, me)
    bpy.context.scene.collection.objects.link(o)
    L = float(dim[2]) * 0.55
    m = Matrix.Scale(L, 4)
    if side < 0:
        m = Matrix.Scale(-1, 4, Vector((1, 0, 0))) @ m
    # 站着的 Q 版宠物（比长度高）：翅膀根在背后 6 成高处。
    # 趴着的四足动物（比高度长）：取身体中线、肩后那一段的最高点，落在背脊上，不挂在肚子侧面
    ry = float(hi[1]) - float(dim[1]) * 0.3
    band = []
    if dim[1] > dim[2]:
        ry = float(lo[1]) + float(dim[1]) * 0.55
        pts = [o.matrix_world @ v.co for o in meshes() if not is_named_part(o.name) for v in o.data.vertices]
        band = [p for p in pts if abs(p.y - ry) < dim[1] * 0.12 and abs(p.x) < dim[0] * 0.25]
    if band:
        top = max(band, key=lambda p: p.z)
        rz, ry = float(top.z) + float(dim[2]) * 0.06, float(top.y)
    else:
        rz = float(lo[2]) + float(dim[2]) * 0.62
    root = Vector((side * float(dim[0]) * 0.12, ry, rz))
    rot = Matrix.Rotation(math.radians(28 * side), 4, "Z") @ Matrix.Rotation(math.radians(-25 * side), 4, "Y")
    o.data.transform(Matrix.Translation(root) @ rot @ m)
    if side < 0:
        o.data.flip_normals()
    for p in o.data.polygons:
        p.use_smooth = True
    set_loop_colors(o, np.tile(np.array(rgba[:3], np.float32), (len(o.data.loops), 1)))
    return o


if OPT.get("add_wings"):
    if any(is_named_part(o.name) for o in meshes()):
        say("加翅膀：模型已经有翅膀部件，跳过")
    else:
        v = OPT["add_wings"]
        rgba = [0.62, 0.9, 1.0, 0.55] if v in ("auto", "1", "yes") else [float(x) / (255 if float(x) > 1 else 1) for x in v.split(",")]
        lo, hi = bbox(meshes())
        make_wing(-1, rgba, lo, hi)
        make_wing(+1, rgba, lo, hi)
        say("加翅膀：在背上加了一对 Wing_L / Wing_R（游戏里会扇）")
        say("  提示：如果模型本来就有翅膀、只是和身体长在一起，请改用 --cut 把它拆成 Wing_L / Wing_R，不然会变成 4 只翅膀")

# ------------------------------------------------------------------ 骨骼和动作（UE 精致版用）
ARM = None
if OPT.get("rig"):
    lo, hi = bbox(meshes())
    dim = hi - lo
    H = float(dim[2])
    body_o = next((o for o in meshes() if o.name.startswith("Body")), meshes()[0])
    wing_os = [o for o in meshes() if is_named_part(o.name)]
    vs = [body_o.matrix_world @ v.co for v in body_o.data.vertices]
    top = [v for v in vs if v.z > lo[2] + H * 0.6]
    head_c = sum(top, Vector()) / max(1, len(top))
    neck_z = float(lo[2]) + H * 0.55
    back_y = float(hi[1]) - float(dim[1]) * 0.3
    tail_vs = [v for v in vs if v.y > back_y and v.z > lo[2] + H * 0.15]
    has_tail = len(tail_vs) > len(vs) * 0.02 and dim[1] > dim[0] * 0.9
    tail_root = Vector((0, float(hi[1]) - float(dim[1]) * 0.32, float(lo[2]) + H * 0.3))
    tail_tip = max(tail_vs, key=lambda v: (v - tail_root).length) if has_tail else None

    ad = bpy.data.armatures.new("PetRig")
    ARM = bpy.data.objects.new("PetRig", ad)
    bpy.context.scene.collection.objects.link(ARM)
    select([ARM])
    bpy.ops.object.mode_set(mode="EDIT")
    eb = ad.edit_bones

    def bone(name, head, tail, parent=None):
        b = eb.new(name)
        b.head, b.tail = head, tail
        if parent:
            b.parent = eb[parent]

    bone("root", Vector((0, 0, lo[2])), Vector((0, 0, lo[2] + H * 0.15)))
    bone("body", Vector((0, 0, lo[2] + H * 0.2)), Vector((0, 0, neck_z)), "root")
    bone("head", Vector((0, head_c.y * 0.5, neck_z)), Vector((0, head_c.y, hi[2])), "body")
    if has_tail:
        mid = tail_root.lerp(tail_tip, 0.5)
        bone("tail_1", tail_root, mid, "body")
        bone("tail_2", mid, tail_tip, "tail_1")
    for w in wing_os:
        wv = [w.matrix_world @ v.co for v in w.data.vertices]
        bone(w.name.lower(), min(wv, key=lambda v: abs(v.x)), max(wv, key=lambda v: abs(v.x)), "body")
    bpy.ops.object.mode_set(mode="OBJECT")

    def smooth(a, b, x):
        t = max(0.0, min(1.0, (x - a) / (b - a)))
        return t * t * (3 - 2 * t)

    # 权重：脖子附近按高度平滑过渡；尾巴按离尾根的距离；翅膀整片跟翅膀骨
    groups = {n: body_o.vertex_groups.new(name=n) for n in ["body", "head"] + (["tail_1", "tail_2"] if has_tail else [])}
    blend = H * 0.08
    for v in body_o.data.vertices:
        c = body_o.matrix_world @ v.co
        wh = smooth(neck_z - blend, neck_z + blend, c.z) if c.y < back_y else 0.0
        wt1 = wt2 = 0.0
        if has_tail:
            behind = smooth(tail_root.y - dim[1] * 0.05, tail_root.y + dim[1] * 0.05, c.y) * smooth(lo[2] + H * 0.12, lo[2] + H * 0.2, c.z)
            along = (c - tail_root).dot((tail_tip - tail_root).normalized()) / max(1e-6, (tail_tip - tail_root).length)
            wt2 = behind * smooth(0.35, 0.65, along)
            wt1 = behind - wt2
            wh *= 1 - behind
        wb = max(0.0, 1 - wh - wt1 - wt2)
        for name, wv in (("body", wb), ("head", wh), ("tail_1", wt1), ("tail_2", wt2)):
            if wv > 0.001 and name in groups:
                groups[name].add([v.index], wv, "REPLACE")
    for w in wing_os:
        w.vertex_groups.new(name=w.name.lower()).add([v.index for v in w.data.vertices], 1.0, "REPLACE")
    for o in [body_o] + wing_os:
        o.parent = ARM
        o.modifiers.new("Armature", "ARMATURE").object = ARM

    # 动作：24 帧/秒。Idle 悬浮呼吸、Flap 扇翅膀、Happy 开心蹦一下
    bpy.context.scene.render.fps = 24
    ARM.animation_data_create()
    pb = ARM.pose.bones
    for b in pb:
        b.rotation_mode = "XYZ"
    TAU = 2 * math.pi
    wing_names = [w.name.lower() for w in wing_os]

    def flap(t, amp, speed=1):
        for n in wing_names:
            sgn = -1 if n.endswith("_l") else 1
            pb[n].rotation_euler = (0, math.radians(amp) * math.sin(TAU * t * speed) * sgn, 0)

    def idle(t):
        pb["root"].location = (0, 0.06 * H * math.sin(TAU * t), 0)  # 骨骼自己的 Y = 朝上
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

    for act_name, frames, fn in (("Idle", 48, idle), ("Flap", 12, wingflap), ("Happy", 36, happy)):
        act = bpy.data.actions.new(act_name)
        act.use_fake_user = True
        ARM.animation_data.action = act
        for f in range(frames + 1):
            for b in pb:
                b.location = (0, 0, 0)
                b.rotation_euler = (0, 0, 0)
            fn(f / frames)
            for b in pb:
                b.keyframe_insert("location", frame=f)
                b.keyframe_insert("rotation_euler", frame=f)
        ARM.animation_data.nla_tracks.new().strips.new(act_name, 0, act)
        ARM.animation_data.action = None
    say(f"骨骼：root/body/head{'/tail_1/tail_2' if has_tail else ''}{''.join('/' + n for n in wing_names)}，动作 Idle、Flap、Happy")

# ------------------------------------------------------------------ 信息
lo, hi = bbox(meshes())
info = {
    "parts": [{"name": o.name, "triangles": sum(len(p.vertices) - 2 for p in o.data.polygons),
               "texture": bool(base_image(o)), "vertex_colors": bool(o.data.color_attributes)} for o in meshes()],
    "triangles": sum(sum(len(p.vertices) - 2 for p in o.data.polygons) for o in meshes()),
    "size_cm": [round(float(v) * 100, 1) for v in (hi - lo)],
    "wings": [o.name for o in meshes() if is_named_part(o.name)],
}
if OPT.get("info"):
    print("INFO " + json.dumps(info, ensure_ascii=False), flush=True)

# ------------------------------------------------------------------ 导出
if DST != "-":
    select(meshes() + ([ARM] if ARM else []), ARM)
    ext = DST.rsplit(".", 1)[-1].lower()
    if ext in ("glb", "gltf"):
        bpy.ops.export_scene.gltf(filepath=DST, export_format="GLB" if ext == "glb" else "GLTF_SEPARATE",
                                  use_selection=True, export_apply=not ARM, export_vertex_color="ACTIVE",
                                  export_all_vertex_colors=False, export_animations=bool(ARM),
                                  export_animation_mode="NLA_TRACKS" if ARM else "ACTIONS")
    elif ext == "obj":
        bpy.ops.wm.obj_export(filepath=DST, export_selected_objects=True, export_colors=True, export_materials=True)
    elif ext == "fbx" and ARM:
        # 带骨骼：整体转身放在骨架物体上（网格跟着骨架走），动作一起烘进 fbx
        ARM.rotation_euler = (0, 0, math.radians(90))
        bpy.ops.export_scene.fbx(filepath=DST, use_selection=True, apply_unit_scale=True,
                                 apply_scale_options="FBX_SCALE_UNITS", axis_forward="X", axis_up="Z",
                                 mesh_smooth_type="FACE", add_leaf_bones=False, path_mode="COPY",
                                 embed_textures=True, colors_type="SRGB", bake_anim=True,
                                 bake_anim_use_nla_strips=True, bake_anim_use_all_actions=False)
        ARM.rotation_euler = (0, 0, 0)
    elif ext == "fbx":
        # UE：X 朝前、Z 朝上、厘米
        for o in meshes():
            o.data.transform(Matrix.Rotation(math.radians(90), 4, "Z"))
        bpy.ops.export_scene.fbx(filepath=DST, use_selection=True, apply_unit_scale=True,
                                 apply_scale_options="FBX_SCALE_UNITS", axis_forward="X", axis_up="Z",
                                 mesh_smooth_type="FACE", add_leaf_bones=False, path_mode="COPY",
                                 embed_textures=True, colors_type="SRGB")
        for o in meshes():
            o.data.transform(Matrix.Rotation(math.radians(-90), 4, "Z"))
    else:
        sys.exit(f"不支持导出 {ext}")
    say("已导出", DST)

# ------------------------------------------------------------------ 检查图
if OPT.get("preview"):
    scene = bpy.context.scene
    scene.render.engine = "BLENDER_WORKBENCH"
    sh = scene.display.shading
    sh.light = "STUDIO"
    has_vc = all(o.data.color_attributes for o in meshes())
    sh.color_type = "VERTEX" if has_vc else ("TEXTURE" if any(base_image(o) for o in meshes()) else "MATERIAL")
    sh.show_cavity = True
    scene.render.resolution_x = scene.render.resolution_y = 512
    w = bpy.data.worlds.get("pv") or bpy.data.worlds.new("pv")
    scene.world = w
    cam = bpy.data.objects.new("pv_cam", bpy.data.cameras.new("pv_cam"))
    scene.collection.objects.link(cam)
    scene.camera = cam
    cam.data.type = "ORTHO"
    lo, hi = bbox(meshes())
    mid = Vector(((lo + hi) / 2).tolist())
    cam.data.ortho_scale = float(max(hi - lo)) * 1.35
    base = str(Path(OPT["preview"]).resolve().with_suffix(""))
    # 模型正面是 -Y（glTF 的 +Z）
    for tag, az in (("front", 0), ("side", 90), ("34", 35)):
        d = Vector((math.sin(math.radians(az)), -math.cos(math.radians(az)), 0.25)).normalized()
        ext = hi - lo
        horiz = abs(math.cos(math.radians(az))) * ext[0] + abs(math.sin(math.radians(az))) * ext[1]
        cam.data.ortho_scale = float(max(horiz, ext[2])) * 1.2
        cam.location = mid + d * 10
        cam.rotation_euler = (mid - cam.location).to_track_quat("-Z", "Y").to_euler()
        scene.render.filepath = f"{base}_{tag}.png"
        bpy.ops.render.render(write_still=True)
        say("检查图", scene.render.filepath)
