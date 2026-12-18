"""用 Blender 从交付的 GLB 生成静态检查图。在角色目录中执行。"""

import math
import os
import sys

import bpy
from mathutils import Vector

bpy.ops.wm.read_factory_settings(use_empty=True)
bpy.ops.import_scene.gltf(filepath=os.path.abspath("velissea.glb"))
sc = bpy.context.scene
# 直接使用交付材质。主光和环境光作用于网格，不将贴图接到自发光。
sc.render.engine = "CYCLES"
sc.cycles.samples = 10
sc.cycles.use_denoising = True
sc.cycles.max_bounces = 2
sc.view_settings.view_transform = "Standard"
sc.world = bpy.data.worlds.new("Studio")
bg = sc.world.node_tree.nodes.get("Background")
bg.inputs[0].default_value = (0.76, 0.797, 0.87, 1)
bg.inputs[1].default_value = 0.43
sc.render.image_settings.file_format = "JPEG"
sc.render.image_settings.quality = 94
sc.render.image_settings.color_mode = "RGB"
sc.render.film_transparent = False
nodes = sc.world.node_tree.nodes
links = sc.world.node_tree.links
light = nodes.new("ShaderNodeLightPath")
add = nodes.new("ShaderNodeMath")
add.operation = "ADD"
add.inputs[1].default_value = 0.43
links.new(light.outputs["Is Camera Ray"], add.inputs[0])
links.new(add.outputs[0], bg.inputs[1])


def aim(o, target):
    o.rotation_euler = (Vector(target) - o.location).to_track_quat("-Z", "Y").to_euler()


def softbox(location, watts, size):
    bpy.ops.object.light_add(type="AREA", location=location)
    ob = bpy.context.object
    ob.data.energy = watts
    ob.data.shape = "DISK"
    ob.data.size = size
    aim(ob, (0, 0, 0.85))


softbox((-2.4, -3.7, 4.7), 114, 3.3)
softbox((2, -2.3, 1.6), 20, 3)
softbox((1, 2.2, 2.9), 36, 2.45)
softbox((-1.35, -3.6, 2.65), 24, 0.36)
softbox((1.16, -3.45, 1.82), 9, 0.24)
bpy.ops.object.camera_add()
cam = sc.camera = bpy.context.object
cam.data.type = "ORTHO"


if "--materials" in sys.argv:
    sc.cycles.samples = 4
    sc.render.resolution_percentage = 100
    sc.render.resolution_x = 900
    sc.render.resolution_y = 680
    for name, h, d, w, angle, e in [
        ("ear", 275, 0, 280, 78, 0),
        ("fingers", 765, 5, 230, 20, 0.03),
        ("knees", 1035, 0, 328, 6, 0.05),
        ("blouse", 464, -20, 414, 10, 0.04),
        ("backdress", 709, 0, 576, 168, 0.09),
        ("crown", 127, -32, 240, 11, 0.055),
        ("shoes", 1368, -43, 257, 24, 0.39),
        ("shoeprofile", 1366, -44, 254, 89, 0.09),
    ]:
        k = 1.6 / 1347
        a = math.radians(angle)
        cam.data.ortho_scale = w * k
        c = Vector((0.313 if name == "fingers" else 0, d * k, (1427 - h) * k))
        cam.location = c + Vector((4 * math.sin(a), -4 * math.cos(a), 4 * e))
        aim(cam, c)
        sc.render.filepath = os.path.abspath("preview/" + name + ".jpg")
        bpy.ops.render.render(write_still=True)
    sys.exit(0)

if "--details" in sys.argv:
    sc.render.resolution_percentage = 100
    for name, h, x, width, angle in [
        ("profile", 273, -10, 420, 90),
        ("collar", 443, 0, 405, 0),
        ("collarside", 430, 0, 400, 60),
        ("straight", 268, 0, 220, 0),
        ("tilt", 268, 0, 255, 38),
    ]:
        sc.render.resolution_x = sc.render.resolution_y = (
            840 if name in ("straight", "tilt") else 1260
        )
        sc.cycles.samples = 4 if name in ("straight", "tilt") else 8
        a = math.radians(angle)
        cam.data.ortho_scale = width * 1.6 / 1347
        center = Vector((0, x * 1.6 / 1347, (1427 - h) * 1.6 / 1347))
        cam.location = center + Vector((4 * math.sin(a), -4 * math.cos(a), 0))
        aim(cam, center)
        sc.render.filepath = os.path.abspath("preview/") + "/" + name + ".jpg"
        bpy.ops.render.render(write_still=True)
    sys.exit(0)


def diagram():
    # 运动示意图的标注只存在于渲染场景，未写入 GLB。
    fontpath = os.environ.get(
        "VELISSEA_FONT", "/System/Library/Fonts/STHeiti Medium.ttc"
    )
    font = bpy.data.fonts.load(fontpath)

    def pigment(name, color):
        mat = bpy.data.materials.new(name)
        mat.use_nodes = True
        node = mat.node_tree.nodes.new("ShaderNodeEmission")
        node.inputs[0].default_value = (*color, 1)
        mat.node_tree.links.new(
            node.outputs[0], mat.node_tree.nodes.get("Material Output").inputs[0]
        )
        return mat

    ink = pigment("墨蓝", (0.024, 0.031, 0.065))
    text = pigment("副标题", (0.11, 0.14, 0.20))
    berry = pigment("酒红", (0.33, 0.025, 0.072))
    blue = pigment("青", (0.01, 0.21, 0.22))
    silver = pigment("银", (0.65, 0.63, 0.64))
    paper = pigment("白", (1, 1, 1))

    def line(points, mat, width=0.0012):
        c = bpy.data.curves.new("指引", "CURVE")
        c.dimensions = "3D"
        c.bevel_depth = width
        c.bevel_resolution = 2
        sp = c.splines.new("POLY")
        sp.points.add(len(points) - 1)
        for v, (x, z) in zip(sp.points, points):
            v.co = (x, -0.42, z, 1)
        o = bpy.data.objects.new("指引", c)
        sc.collection.objects.link(o)
        o.visible_shadow = False
        o.data.materials.append(mat)

    def label(x, z, body, color=ink, size=0.032):
        bpy.ops.object.text_add(location=(x, -0.45, z), rotation=(math.pi / 2, 0, 0))
        o = bpy.context.object
        o.visible_shadow = False
        o.data.body = body
        o.data.font = font
        o.data.size = size
        o.data.materials.append(color)

    def pin(x, z, color):
        for r, mat, y in [(0.010, paper, -0.430), (0.0065, color, -0.447)]:
            bpy.ops.mesh.primitive_uv_sphere_add(radius=r, location=(x, y, z))
            bpy.context.object.visible_shadow = False
            bpy.context.object.data.materials.append(mat)

    label(-1, 1.735, "薇莉瑟  /  发束与裙摆运动参考", ink, 0.054)
    label(0.651, 1.736, "VELISSEA     /     02", berry, 0.035)
    line([(-1, 1.692), (1, 1.692)], silver)
    pts = [
        (-0.139, 1.474),
        (-0.189, 1.404),
        (-0.207, 1.294),
        (-0.258, 1.148),
        (-0.306, 1.025),
        (-0.283, 0.900),
    ]
    line(pts, blue, 0.0025)
    for x, z in pts:
        pin(x, z, blue)

    def note(x, z, anchor, title, detail, mat):
        side = 1 if x > 0 else -1
        line(
            [
                anchor,
                (side * 0.417, z - 0.025),
                (side * (0.462 if side == 1 else 0.545), z - 0.025),
            ],
            mat,
        )
        pin(*anchor, mat)
        label(x, z, title, mat, 0.039)
        label(x, z - 0.075, detail, text, 0.031)

    note(-1, 1.525, pts[0], "01   发圈", "固定在头部，起点轻摆。", blue)
    note(-1, 1.316, pts[2], "02   马尾中段", "主束带动两束辅发。", blue)
    note(-1, 1.111, pts[4], "03   卷曲发梢", "减速后回摆，保留卷度。", blue)
    note(0.49, 1.565, (0.055, 1.502), "04   皇冠与刘海", "跟随头部，避免遮眼。", berry)
    note(
        0.49, 1.32, (0.148, 1.335), "05   蝴蝶结与垂带", "跟随发根，与袖口留空。", berry
    )
    note(0.49, 0.885, (0.102, 0.923), "06   裙腰", "贴合腰部，随骨盆转动。", berry)
    note(0.49, 0.68, (0.247, 0.638), "07   双层下摆", "八区联动，后片随风扬起。", berry)
    for i in [-1, 0, 1]:
        line([(0.11 * i, 0.926), (0.172 * i, 0.79), (0.255 * i, 0.634)], berry, 0.0014)
        pin(0.255 * i, 0.634, berry)
    label(-1, 0.695, "左右对称  /  每侧五节", ink, 0.033)
    label(-1, 0.641, "圆点表示建议的弯曲位置。", text, 0.03)
    sc.render.resolution_percentage = 100
    sc.render.resolution_x = 1920
    sc.render.resolution_y = 1170
    cam.data.ortho_scale = 2.16
    cam.location = (0, -4, 1.155)
    aim(cam, (0, 0, 1.155))
    sc.cycles.samples = 6
    sc.render.filepath = os.path.abspath("concept/motion.jpg")
    bpy.ops.render.render(write_still=True)


def compare():
    """等高对照。左边为全身图的正面参考，右边为 GLB 的正交渲染。"""
    model = next(o for o in sc.objects if o.type == "MESH")
    model.location.x = 0.452
    scale = 1.60 / (1427 - 80)
    bpy.ops.mesh.primitive_plane_add(
        size=2, location=(-0.452, 0.4, 0.8), rotation=(math.pi / 2, 0, 0)
    )
    plane = bpy.context.object
    plane.scale = (369 * scale, 725 * scale, 1)
    for loop in plane.data.uv_layers.active.data:
        u, v = loop.uv
        loop.uv = (
            (618 + 738 * (u - 0.5)) / 2720,
            1 - (753.5 - 1450 * (v - 0.5)) / 1530,
        )
    original = bpy.data.materials.new("全身设定")
    original.use_nodes = True
    tree = original.node_tree
    ref = tree.nodes.new("ShaderNodeTexImage")
    ref.image = bpy.data.images.load(os.path.abspath("concept/body.jpeg"))
    emission = tree.nodes.new("ShaderNodeEmission")
    tree.links.new(ref.outputs[0], emission.inputs[0])
    tree.links.new(emission.outputs[0], tree.nodes.get("Material Output").inputs[0])
    plane.data.materials.append(original)
    plane.visible_diffuse = plane.visible_shadow = plane.visible_glossy = False
    cam.location = (0, -5, 0.8)
    aim(cam, (0, 0, 0.8))
    cam.data.ortho_scale = 1.8
    sc.render.resolution_x = sc.render.resolution_y = 1600
    sc.render.resolution_percentage = 100
    sc.cycles.samples = 6
    sc.render.filepath = os.path.abspath("preview/comparison.jpg")
    bpy.ops.render.render(write_still=True)


if "--compare" in sys.argv:
    compare()
    sys.exit(0)


def overview():
    """三份 GLB 实例并排展示。大图为斜侧脸，两张全身图共用比例。"""
    model = next(o for o in sc.objects if o.type == "MESH")
    model.location.x = 0.40
    for x, deg, scale in [(-0.97, 30, 3.24), (1.23, 180, 1.0)]:
        copy = model.copy()
        sc.collection.objects.link(copy)
        copy.location = (x, 0, 1.60 * (1 - scale))
        copy.rotation_mode = "XYZ"
        copy.rotation_euler.z = math.radians(deg)
        copy.scale *= scale
    cam.location = (0, -6, 0.8)
    aim(cam, (0, 0, 0.8))
    cam.data.ortho_scale = 3.5
    sc.cycles.samples = 8
    sc.render.resolution_x = 2560
    sc.render.resolution_y = 1280
    sc.render.resolution_percentage = 100
    sc.render.filepath = os.path.abspath("preview/overview.jpg")
    bpy.ops.render.render(write_still=True)


if "--overview" in sys.argv:
    overview()
    sys.exit(0)
if "--motion" in sys.argv:
    diagram()
    sys.exit(0)
quick = "--quick" in sys.argv
sc.render.resolution_percentage = 50 if quick else 100
if quick:
    sc.cycles.samples = 3
for name, deg in [
    ("front", 0),
    ("side", 90),
    ("back", 180),
    ("quarter", 35),
    ("portrait", 38),
    ("face", 0),
]:
    if "--closed" in sys.argv and name != "face":
        continue
    face = name in ("face", "portrait")
    ang = math.radians(deg)
    center = (0, 0, 1.411) if face else (0, 0, 0.8)
    cam.location = Vector(center) + Vector(
        (4 * math.sin(ang), -4 * math.cos(ang), 0.18 if deg == 35 else 0)
    )
    aim(cam, center)
    cam.data.ortho_scale = 0.54 if face else 1.76
    sc.render.resolution_x = 1440 if face else 1120
    sc.render.resolution_y = 1320 if face else 1680
    sc.render.filepath = os.path.abspath(
        ("/tmp/vel_" if quick else "preview/") + name + ".jpg"
    )
    if "--closed" not in sys.argv:
        bpy.ops.render.render(write_still=True)

# 用独立眼片检查闭眼外形。眼线小片按上睑一起压扁，不保存修改。
ob = next(o for o in sc.objects if o.type == "MESH")
me = ob.data
eye = {
    loop.vertex_index
    for loop, uv in zip(me.loops, me.uv_layers.active.data)
    if 0.18 < uv.uv.x < 0.38 and 0.04 < uv.uv.y < 0.19
}
assert len(eye) == 520
low = min(me.vertices[i].co.z for i in eye)
high = max(me.vertices[i].co.z for i in eye)
pivot = low + 0.15 * (high - low)
# 眼睑和外眼角与眼片一起压缩
eye |= {
    loop.vertex_index
    for loop, uv in zip(me.loops, me.uv_layers.active.data)
    if 0.07 < uv.uv.y < 0.185
    and (1378 / 2048 <= uv.uv.x <= 1534 / 2048 or 1702 / 2048 <= uv.uv.x <= 1857 / 2048)
    and 1.37 < me.vertices[loop.vertex_index].co.z < 1.398
}
print("眼片及眼睑顶点", len(eye))
original = {i: me.vertices[i].co.z for i in eye}
for name, ratio in [("blink", 0.10), ("blink_soft", 0.02), ("blink_closed", 0.001)]:
    if "--closed" in sys.argv and name != "blink_closed":
        continue
    for i, z in original.items():
        me.vertices[i].co.z = pivot + ratio * (z - pivot)
    me.update()
    sc.render.filepath = os.path.abspath(
        ("/tmp/vel_" if quick else "preview/") + name + ".jpg"
    )
    bpy.ops.render.render(write_still=True)
