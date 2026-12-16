"""Blender 脚本：给“人形”宠物（比如金发女王 Aurelia）加一套能柔和弯曲的骨骼，摆飞行姿势，出预览图。

和 rig_pet.py 的区别：rig_pet.py 是每块整块跟一根骨头硬转（适合大肥鱼那种拆块模型）；
这里是真正的蒙皮：肩、肘、膝、腰这些关节处的顶点按离骨头的远近分权重，弯起来是柔和的。
另外给裙摆加 8 根骨头、每条双马尾加 5 节骨链，飞的时候能往后飘。

    blender -b -P tools/ue_pet/rig_humanoid.py -- 输入.glb 输出文件夹 [--preview]
    （也可以 pip install bpy 后直接 python rig_humanoid.py -- ...）

做了什么：
1. 读入模型，按“互不相连的部件”分组，再按位置认出是头、双马尾、身子、袖子、手臂、手指、裙子、腿、鞋。
2. 补结构（12-16 检查发现衣服下面没有身体）：在裙子里补一个髋部（白色衬裤），腿往后弯时大腿根不会露出空洞。
   手臂上端藏在袖子里，袖子和上臂绑在同一根骨头上，抬手时一起动，不会露缝。
3. 加骨骼（关节位置在 JOINTS 里，按 Aurelia 量好的；换别的模型要重新量）。
4. 算权重：每个顶点只在“它那类部件允许的骨头”里，按到骨头线段的距离分权重（距离 4 次方反比，最多 3 根）。
   裙摆按高度从髋部渐变到裙摆骨头。
5. 摆飞行姿势（参考站长给的 blonde_princess_fly_pose.png）：身体前倾、双臂往后张开、一条腿往后弯、双马尾往后飘。
6. 输出：rigged.blend（绑好骨的工程）、<名字>_rigged.glb（静止姿势 + 骨骼）、
   --preview 时出 preview_rest.png（绑骨后静止）和 preview_fly.png（飞行姿势）各四个角度。
"""
import math
import os
import sys

import bpy  # 必须在 bmesh 之前（用 pip 装的 bpy 时）
import bmesh
import numpy as np
from mathutils import Matrix, Vector

argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
if len(argv) < 2:
    raise SystemExit("用法：rig_humanoid.py -- 输入.glb 输出文件夹 [--preview] [--size 512]")
SRC, OUT = argv[0], argv[1]
PREVIEW = "--preview" in argv
SIZE = int(argv[argv.index("--size") + 1]) if "--size" in argv else 512
NAME = os.path.splitext(os.path.basename(SRC))[0]
os.makedirs(OUT, exist_ok=True)

# ---------------- 关节位置（Blender 坐标：Z 朝上、脸朝 -Y、角色的左手在 +X），单位米，模型高 1.6
# 按 Aurelia.glb 各部件的截面中心量出来的。左右对称，只写左边（+X），右边自动镜像。
JOINTS = {
    "pelvis": ((0, -0.025, 0.86), (0, -0.03, 1.00)),
    "spine": ((0, -0.03, 1.00), (0, -0.025, 1.12)),
    "chest": ((0, -0.025, 1.12), (0, -0.01, 1.24)),
    "neck": ((0, -0.01, 1.24), (0, -0.01, 1.30)),
    "head": ((0, -0.01, 1.30), (0, -0.01, 1.55)),
    "upperarm.L": ((0.125, 0.015, 1.19), (0.19, 0.02, 1.0)),
    "forearm.L": ((0.19, 0.02, 1.0), (0.245, 0.02, 0.855)),
    "hand.L": ((0.245, 0.02, 0.855), (0.31, 0.02, 0.73)),
    "thigh.L": ((0.068, -0.025, 0.86), (0.066, -0.01, 0.47)),
    "shin.L": ((0.066, -0.01, 0.47), (0.056, 0.0, 0.09)),
    "foot.L": ((0.056, 0.0, 0.09), (0.052, -0.085, 0.02)),
}
PARENT = {
    "pelvis": None, "spine": "pelvis", "chest": "spine", "neck": "chest", "head": "neck",
    "upperarm": "chest", "forearm": "upperarm", "hand": "forearm",
    "thigh": "pelvis", "shin": "thigh", "foot": "shin",
}
# 双马尾骨链：从发圈往下沿发束中心
TAIL_PTS = [(0.146, 0.078, 1.494), (0.182, 0.104, 1.407), (0.21, 0.121, 1.27),
            (0.27, 0.165, 1.132), (0.298, 0.176, 1.007), (0.312, 0.171, 0.88)]
# 裙摆：腰口（高 0.93、半径约 0.1）到下摆（高 0.61、半径约 0.26），8 个方向
SKIRT_TOP, SKIRT_BOT, SKIRT_R0, SKIRT_R1, SKIRT_CY = 0.93, 0.61, 0.10, 0.26, -0.025
SKIRT_N = 8


def mirror(p):
    return (-p[0], p[1], p[2])


# ---------------- 读入、分部件
def load():
    bpy.ops.wm.read_factory_settings(use_empty=True)
    bpy.ops.import_scene.gltf(filepath=SRC)
    obj = [o for o in bpy.context.scene.objects if o.type == "MESH"][0]
    bpy.context.view_layer.objects.active = obj
    obj.select_set(True)
    bpy.ops.object.transform_apply(location=True, rotation=True, scale=True)
    return obj


def loose_parts(obj):
    bm = bmesh.new()
    bm.from_mesh(obj.data)
    bm.verts.ensure_lookup_table()
    seen, parts = set(), []
    for v in bm.verts:
        if v.index in seen:
            continue
        stack, comp = [v], []
        seen.add(v.index)
        while stack:
            x = stack.pop()
            comp.append(x.index)
            for e in x.link_edges:
                y = e.other_vert(x)
                if y.index not in seen:
                    seen.add(y.index)
                    stack.append(y)
        parts.append(comp)
    bm.free()
    return parts


def classify(co, idx):
    p = co[idx]
    mn, mx, c = p.min(0), p.max(0), p.mean(0)
    side = "L" if c[0] > 0 else "R"
    if mx[2] < 0.11:
        return "foot." + side
    if mn[2] < 0.05 and mx[2] > 0.8:
        return "leg." + side
    if abs(c[0]) > 0.2 and mn[2] > 0.68 and mx[2] < 0.8:
        return "finger." + side
    if mx[2] < 0.96 and mn[2] > 0.55 and (mx[0] - mn[0]) > 0.3:
        return "skirt"
    if abs(c[0]) > 0.15 and mn[2] < 0.8 and mx[2] < 1.1:
        return "arm." + side
    if mn[2] < 1.2 and abs(c[0]) > 0.18 and c[1] > 0.05:
        return "twintail." + side
    if abs(c[0]) > 0.09 and 0.99 < c[2] < 1.25 and mx[2] < 1.24:
        return "sleeve." + side
    if c[2] < 1.28:
        return "torso"
    return "head"


# ---------------- 补髋部：裙子里一个白色的椭球（衬裤），挡住大腿根
def add_hips(obj, co, kinds, parts):
    me = obj.data
    uv = me.uv_layers.active.data
    # 取长袜（腿部件靠上一点）的 UV，颜色是白的
    leg = [i for i, k in zip(range(len(parts)), kinds) if k == "leg.L"][0]
    legv = parts[leg]
    ref_v = min(legv, key=lambda v: abs(co[v][2] - 0.7) + abs(co[v][1] - 0.04))
    ref_uv = None
    for loop in me.loops:
        if loop.vertex_index == ref_v:
            ref_uv = uv[loop.index].uv.copy()
            break
    bm = bmesh.new()
    bm.from_mesh(me)
    n0 = len(bm.verts)
    ret = bmesh.ops.create_uvsphere(bm, u_segments=16, v_segments=10, radius=1.0)
    for v in ret["verts"]:
        v.co = Vector((v.co.x * 0.135, v.co.y * 0.10 - 0.028, v.co.z * 0.075 + 0.875))
    uvl = bm.loops.layers.uv.active
    for f in {f for v in ret["verts"] for f in v.link_faces}:
        f.material_index = 0
        for loop in f.loops:
            loop[uvl].uv = ref_uv
    bm.to_mesh(me)
    bm.free()
    return list(range(n0, len(me.vertices)))


# ---------------- 骨骼
def build_armature():
    arm = bpy.data.armatures.new(NAME + "_Skeleton")
    rig = bpy.data.objects.new(NAME + "_Rig", arm)
    bpy.context.scene.collection.objects.link(rig)
    bpy.context.view_layer.objects.active = rig
    bpy.ops.object.mode_set(mode="EDIT")
    eb = arm.edit_bones
    root = eb.new("root")
    root.head, root.tail = (0, 0, 0), (0, 0, 0.15)

    def add(name, h, t, parent):
        b = eb.new(name)
        b.head, b.tail = h, t
        b.parent = eb[parent] if parent else root
        b.use_connect = False
        return b

    for name, (h, t) in JOINTS.items():
        base = name.split(".")[0]
        par = PARENT[base]
        if name.endswith(".L"):
            add(name, h, t, par + ".L" if par in ("upperarm", "forearm", "thigh", "shin") else par)
            add(name[:-2] + ".R", mirror(h), mirror(t),
                par + ".R" if par in ("upperarm", "forearm", "thigh", "shin") else par)
        else:
            add(name, h, t, par)
    for side, f in (("L", lambda p: p), ("R", mirror)):
        prev = "head"
        for i in range(len(TAIL_PTS) - 1):
            nm = f"twintail{i + 1}.{side}"
            add(nm, f(TAIL_PTS[i]), f(TAIL_PTS[i + 1]), prev)
            prev = nm
    for i in range(SKIRT_N):
        a = 2 * math.pi * i / SKIRT_N
        d = (math.sin(a), -math.cos(a))  # i=0 正前方（-Y）
        h = (d[0] * SKIRT_R0, SKIRT_CY + d[1] * SKIRT_R0, SKIRT_TOP)
        t = (d[0] * SKIRT_R1, SKIRT_CY + d[1] * SKIRT_R1, SKIRT_BOT)
        add(f"skirt{i}", h, t, "pelvis")
    bpy.ops.object.mode_set(mode="OBJECT")
    return rig


def seg_dist(p, a, b):
    ab = b - a
    t = np.clip(((p - a) @ ab) / (ab @ ab), 0, 1)
    return np.linalg.norm(p - (a + t[:, None] * ab), axis=1), t


ALLOWED = {
    "head": ["head"],
    "torso": ["pelvis", "spine", "chest", "neck", "head"],
    "sleeve": ["upperarm.{s}", "chest"],
    "arm": ["upperarm.{s}", "forearm.{s}", "hand.{s}"],
    "finger": ["hand.{s}"],
    "leg": ["thigh.{s}", "shin.{s}", "foot.{s}"],
    "foot": ["foot.{s}"],
    "twintail": ["head"] + [f"twintail{i}.{{s}}" for i in range(1, len(TAIL_PTS))],
    "hips": ["pelvis", "thigh.L", "thigh.R"],
}
BIAS = {"chest": 3.0, "head": 0.6}   # 袖子主要跟上臂；双马尾根部才跟头


def skin(obj, rig, co, groups):
    bones = {b.name: (np.array(b.head_local), np.array(b.tail_local)) for b in rig.data.bones}
    vg = {n: obj.vertex_groups.new(name=n) for n in bones if n != "root"}
    for kind, idx in groups.items():
        idx = np.array(idx)
        p = co[idx]
        base, _, side = kind.partition(".")
        if base == "skirt":
            _skin_skirt(p, idx, bones, vg)
            continue
        names = [n.format(s=side) for n in ALLOWED[base]]
        d = np.stack([seg_dist(p, *bones[n])[0] * BIAS.get(n, 1.0) for n in names], 1)
        w = 1.0 / (d + 0.004) ** 4
        _assign(w, names, idx, vg)


def _skin_skirt(p, idx, bones, vg):
    names = [f"skirt{i}" for i in range(SKIRT_N)]
    ang = np.arctan2(p[:, 0], -(p[:, 1] - SKIRT_CY))
    w = []
    for i in range(SKIRT_N):
        a = 2 * math.pi * i / SKIRT_N
        da = np.abs((ang - a + math.pi) % (2 * math.pi) - math.pi)
        w.append(np.clip(1 - da / (2 * math.pi / SKIRT_N), 0, 1))
    w = np.stack(w, 1)
    t = np.clip((SKIRT_TOP - p[:, 2]) / (SKIRT_TOP - SKIRT_BOT), 0, 1) ** 0.8
    w = w / w.sum(1, keepdims=True) * t[:, None]
    w = np.concatenate([w, (1 - t)[:, None]], 1)
    _assign(w, names + ["pelvis"], idx, vg)


def _assign(w, names, idx, vg):
    k = min(3, len(names))
    top = np.argsort(-w, 1)[:, :k]
    for row, vi in enumerate(idx):
        ws = w[row, top[row]]
        ws = ws / ws.sum()
        for j, wt in zip(top[row], ws):
            if wt > 0.01:
                vg[names[j]].add([int(vi)], float(wt), "ADD")


# ---------------- 摆姿势：在骨架空间里绕关节转（世界轴），从父到子依次做
def rotate_bone(rig, name, axis, deg):
    pb = rig.pose.bones[name]
    bpy.context.view_layer.update()
    head = pb.matrix.to_translation()
    r = Matrix.Rotation(math.radians(deg), 4, Vector(axis).normalized())
    pb.matrix = Matrix.Translation(head) @ r @ Matrix.Translation(-head) @ pb.matrix
    bpy.context.view_layer.update()


def fly_pose(rig):
    """参考图：身体前倾往前飞，双臂往后张开，左腿屈膝往后，双马尾往后飘。

    角度都绕世界轴（右手定则）：绕 X 转正角度 = 朝下的骨头往后（+Y）摆、朝上的骨头往前（-Y）倒。
    """
    for pb in rig.pose.bones:
        pb.matrix_basis = Matrix.Identity(4)
    X, Y, Z = (1, 0, 0), (0, 1, 0), (0, 0, 1)
    rotate_bone(rig, "pelvis", X, 24)         # 整个人前倾
    rotate_bone(rig, "chest", X, -8)          # 胸口挺起一点
    rotate_bone(rig, "head", X, -18)          # 抬头看前方
    rotate_bone(rig, "head", Z, -8)
    for s, sg in (("L", 1), ("R", -1)):
        rotate_bone(rig, f"upperarm.{s}", Y, -12 * sg)   # 往外张开一点
        rotate_bone(rig, f"upperarm.{s}", X, 40)         # 往后摆
        rotate_bone(rig, f"forearm.{s}", X, 12)
    rotate_bone(rig, "upperarm.R", Y, 14)                # 一只手张得更开（参考图前面那只手）
    rotate_bone(rig, "thigh.L", X, 30)                   # 左腿往后
    rotate_bone(rig, "shin.L", X, 70)                    # 屈膝，小腿往后上
    rotate_bone(rig, "foot.L", X, 25)
    rotate_bone(rig, "thigh.R", X, 6)
    rotate_bone(rig, "shin.R", X, 22)
    rotate_bone(rig, "foot.R", X, 30)
    for s, sg in (("L", 1), ("R", -1)):
        for i in range(1, len(TAIL_PTS)):
            rotate_bone(rig, f"twintail{i}.{s}", X, 10 + 5 * i)   # 往后飘、越往梢越平
            rotate_bone(rig, f"twintail{i}.{s}", Y, -3 * sg)
    for i in range(SKIRT_N):
        a = 2 * math.pi * i / SKIRT_N
        back = -math.cos(a)  # 前方 -1，后方 +1
        # 往前飞，风把裙摆往后吹：前面贴身、后面稍微扬起；不扬太高，免得走光
        flare = -3 - 4 * back
        # 给往后弯的左腿让位：左后方那几片多扬一点
        if math.sin(a) > 0.3 and back > 0.3:
            flare -= 6
        rotate_bone(rig, f"skirt{i}", (math.cos(a), math.sin(a), 0), flare)


# ---------------- 渲染预览
def setup_render():
    sc = bpy.context.scene
    sc.render.engine = "CYCLES"
    sc.cycles.device = "CPU"
    sc.cycles.samples = 24
    sc.cycles.use_denoising = True
    sc.render.resolution_x = sc.render.resolution_y = SIZE
    sc.render.film_transparent = False
    sc.view_settings.view_transform = "Standard"
    w = bpy.data.worlds.new("W")
    w.use_nodes = True
    w.node_tree.nodes["Background"].inputs[0].default_value = (1, 1, 1, 1)
    w.node_tree.nodes["Background"].inputs[1].default_value = 0.9
    sc.world = w
    sun = bpy.data.objects.new("Sun", bpy.data.lights.new("Sun", "SUN"))
    sun.data.energy = 2.0
    sun.rotation_euler = (math.radians(50), 0, math.radians(-30))
    sc.collection.objects.link(sun)
    cam = bpy.data.objects.new("Cam", bpy.data.cameras.new("Cam"))
    cam.data.type = "ORTHO"
    cam.data.ortho_scale = 1.9
    sc.collection.objects.link(cam)
    sc.camera = cam
    return cam


def shoot(cam, path, views):
    from PIL import Image
    tiles = []
    for i, yaw in enumerate(views):
        a = math.radians(yaw)
        cam.location = (math.sin(a) * 4, -math.cos(a) * 4, 0.82)
        cam.rotation_euler = (math.radians(90), 0, a)
        bpy.context.scene.render.filepath = f"{path}_{i}.png"
        bpy.ops.render.render(write_still=True)
        tiles.append(Image.open(f"{path}_{i}.png").convert("RGB"))
        os.remove(f"{path}_{i}.png")
    sheet = Image.new("RGB", (SIZE * len(tiles), SIZE), "white")
    for i, t in enumerate(tiles):
        sheet.paste(t, (i * SIZE, 0))
    sheet.save(path + ".png")


def main():
    obj = load()
    parts = loose_parts(obj)
    co = np.array([v.co[:] for v in obj.data.vertices])
    kinds = [classify(co, p) for p in parts]
    groups = {}
    for k, p in zip(kinds, parts):
        groups.setdefault(k, []).extend(p)
    print("部件分类：", {k: len(v) for k, v in sorted(groups.items())})
    groups["hips"] = add_hips(obj, co, kinds, parts)
    co = np.array([v.co[:] for v in obj.data.vertices])
    rig = build_armature()
    skin(obj, rig, co, groups)
    obj.parent = rig
    mod = obj.modifiers.new("Armature", "ARMATURE")
    mod.object = rig
    bpy.ops.wm.save_as_mainfile(filepath=os.path.join(OUT, "rigged.blend"))
    bpy.ops.object.select_all(action="DESELECT")
    obj.select_set(True)
    rig.select_set(True)
    bpy.ops.export_scene.gltf(filepath=os.path.join(OUT, NAME + "_rigged.glb"), use_selection=True,
                              export_animations=False)
    if PREVIEW:
        cam = setup_render()
        views = [0, 90, 180, 35]
        shoot(cam, os.path.join(OUT, "preview_rest"), views)
        fly_pose(rig)
        shoot(cam, os.path.join(OUT, "preview_fly"), [0, 90, 180, -55])
        bpy.ops.wm.save_as_mainfile(filepath=os.path.join(OUT, "rigged_flypose.blend"))
    print("完成：", OUT)


main()
