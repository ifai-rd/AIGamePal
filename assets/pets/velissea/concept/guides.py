"""从设定和 Blender 正交渲染制作比例核对图。在角色目录执行。"""

import itertools
import math
import os

import bpy

bpy.ops.wm.read_factory_settings(use_empty=True)
s = bpy.context.scene
s.render.engine = "CYCLES"
s.cycles.samples = 4
s.cycles.use_denoising = False
s.cycles.max_bounces = 0
s.render.resolution_percentage = 100
s.view_settings.view_transform = "Standard"
s.render.image_settings.file_format = "JPEG"
s.render.image_settings.quality = 94
s.world = bpy.data.worlds.new("白")
s.world.node_tree.nodes.get("Background").inputs[0].default_value = (1, 1, 1, 1)
bpy.ops.object.camera_add(location=(0, -8, 0), rotation=(math.pi / 2, 0, 0))
cam = s.camera = bpy.context.object
cam.data.type = "ORTHO"
font = bpy.data.fonts.load("/System/Library/Fonts/STHeiti Medium.ttc")


def mat(color=None, file=None):
    m = bpy.data.materials.new("色")
    t = m.node_tree
    em = t.nodes.new("ShaderNodeEmission")
    if file:
        node = t.nodes.new("ShaderNodeTexImage")
        node.image = bpy.data.images.load(os.path.abspath(file), check_existing=True)
        t.links.new(node.outputs[0], em.inputs[0])
    else:
        em.inputs[0].default_value = (*color, 1)
    t.links.new(em.outputs[0], t.nodes.get("Material Output").inputs[0])
    return m


ink = mat((0.021, 0.026, 0.057))
gray = mat((0.15, 0.17, 0.22))
light = mat((0.74, 0.74, 0.77))
red = mat((0.41, 0.028, 0.08))
teal = mat((0.003, 0.23, 0.225))
amber = mat((0.49, 0.206, 0.013))


def begin(w, h):
    global W, H
    W = w
    H = h
    for o in list(s.objects):
        if o != cam:
            bpy.data.objects.remove(o, do_unlink=True)
    s.render.resolution_x = W
    s.render.resolution_y = H
    cam.data.ortho_scale = W / 1000


def pos(x, y, z):
    return ((x - W / 2) / 1000, -z / 1000, (H / 2 - y) / 1000)


def rect(x, y, w, h, m, z=10, angle=0):
    bpy.ops.mesh.primitive_plane_add(
        size=1, location=pos(x, y, z), rotation=(math.pi / 2, angle, 0)
    )
    o = bpy.context.object
    o.scale = (w / 1000, h / 1000, 1)
    o.data.materials.append(m)
    return o


def tile(path, x, y, w, h, u, v, k):
    ob = rect(x, y, w, h, mat(file=path), 0)
    im = next(
        n.image for n in ob.data.materials[0].node_tree.nodes if n.type == "TEX_IMAGE"
    )
    for loop in ob.data.uv_layers.active.data:
        a, b = loop.uv
        loop.uv = (
            (u + w * (a - 0.5) / k) / im.size[0],
            1 - (v - h * (b - 0.5) / k) / im.size[1],
        )


def label(x, y, text, size=36, m=ink, align="CENTER"):
    bpy.ops.object.text_add(location=pos(x, y, 35), rotation=(math.pi / 2, 0, 0))
    o = bpy.context.object
    o.data.font = font
    o.data.body = text
    o.data.size = size / 1000
    o.data.align_x = align
    o.data.align_y = "CENTER"
    o.data.materials.append(m)


def title(a, b):
    label(56, 65, a, 54, ink, "LEFT")
    label(W - 56, 70, b, 32, red, "RIGHT")
    rect(W / 2, 119, W - 112, 1.8, light)


def finish(name):
    s.render.filepath = os.path.abspath("preview/" + name + ".jpg")
    bpy.ops.render.render(write_still=True)


def ruler(x, y, w, m):
    rect(x, y, w, 2.5, m, 16)
    for a in [-1, 1]:
        rect(x + a * w / 2, y, 3.1, 21, m, 18)


begin(2400, 1370)
title("薇莉瑟   /   正面比例核对", "全身图冠顶至鞋底  1 347 px     ·     模型  1.600 m")
rect(1220, 728, 1.8, 1150, light)
for i, x in enumerate([314, 911, 1522, 2104]):
    face = i < 2
    ref = i % 2 == 0
    label(x, 172, "全身设定" if ref else "模型正视图", 35, gray if ref else teal)
    k = 2.78 if face else 0.69
    h = 235 if face else 753.5
    y = 644 if face else 667
    if ref:
        tile(
            "concept/body.jpeg",
            x,
            y,
            582 if face else 495,
            871 if face else 953,
            618,
            h,
            k,
        )
    elif face:
        f = 1440 / 0.54 * 1.6 / 1347
        tile(
            "preview/face.jpg",
            x,
            y,
            582,
            871,
            720,
            660 + (h - 1427 + 1.411 * 1347 / 1.6) * f,
            k / f,
        )
    else:
        f = 1680 / 1.76 * 1.6 / 1347
        tile("preview/front.jpg", x, y, 495, 953, 560, 840, k / f)
    data = (
        [
            (274, "瞳距", 76, 76, red),
            (310, "脸颊", 113, 113.2, teal),
            (325, "下颌", 97, 97.4, amber),
        ]
        if face
        else [
            (423, "肩袖", 252, 252.8, red),
            (605, "束腰", 148, 148, teal),
            (848, "外裙", 440, 444.6, amber),
        ]
    )
    for j, (row, n, a, b, m) in enumerate(data):
        num = a if ref else b
        ruler(x, y + (row - h) * k, num * k, m)
        label(x + (j - 1) * 178, 1190, n, 32, m)
        label(x + (j - 1) * 178, 1241, str(num), 40, ink)
label(
    1200,
    1323,
    "单位为原画像素。按同一身高换算，脸颊和下颌分别取全身图第 310、325 行的皮肤外缘，不含鬓发。",
    29,
    gray,
)
finish("proportions")
begin(2250, 1240)
title("薇莉瑟   /   正侧脸轮廓", "青线为设定图鼻梁至下巴的轮廓")
# 以虹膜和下颌转折的中点定位。五官图每两像素对应正面全身图一像素。
for i, x in enumerate([390, 1125, 1860]):
    label(
        x, 175, ["侧脸设定", "模型正侧面", "叠线核对"][i], 36, teal if i == 0 else ink
    )
    k = 2.63
    y = 657
    if i == 0:
        tile("concept/face.jpeg", x, y, 706, 886, 1685, 507, k / 2)
    else:
        tile("preview/profile.jpg", x, y, 706, 886, 630, 630 - 16 * 3, k / 3)
    if i != 2:
        continue
    curve = [
        (1508, 542),
        (1508, 550),
        (1507, 558),
        (1503, 566),
        (1496, 574),
        (1486, 582),
        (1477, 589),
        (1480, 598),
        (1485, 606),
        (1490, 614),
        (1495, 622),
        (1496, 630),
        (1500, 638),
        (1509, 646),
        (1511, 654),
        (1517, 662),
        (1522, 670),
        (1525, 678),
        (1529, 686),
        (1532, 694),
        (1538, 701),
        (1550, 701),
        (1562, 698),
        (1580, 692),
    ]

    def point(a, b, x=x, y=y, k=k):
        return x + (a - 1685) * k / 2, y + (b - 507) * k / 2

    for p, q in itertools.pairwise(curve):
        a, b = point(*p)
        c, d = point(*q)
        rect(
            (a + c) / 2,
            (b + d) / 2,
            math.hypot(c - a, d - b) + 1.3,
            2.6,
            teal,
            18,
            math.atan2(d - b, c - a),
        )
    for a, b in [(1477, 589), (1509, 646), (1538, 701)]:
        px, py = point(a, b)
        rect(px - 34, py, 56, 1.6, teal, 15)
label(
    1125,
    1170,
    "以眼睛和下巴定位，等比放大。青线取自五官设定图，短线标出鼻尖、唇线和下巴的位置。",
    31,
    gray,
)
finish("profile_check")
begin(2310, 1060)
title("薇莉瑟   /   翻领与胸前细节", "翻领   /   褶边   /   领结   /   泡袖")
for i, x in enumerate([397, 1155, 1913]):
    label(
        x,
        177,
        ["全身设定局部", "模型正面", "模型斜侧面"][i],
        36,
        teal if i == 0 else ink,
    )
    if not i:
        tile("concept/body.jpeg", x, 614, 731, 648, 618, 456, 1.88)
    else:
        tile(
            "preview/" + ("collar" if i == 1 else "collarside") + ".jpg",
            x,
            614,
            731,
            648,
            630,
            630 + (13 if i == 1 else 26) * 1260 / (405 if i == 1 else 400),
            1.88 * (405 if i == 1 else 400) / 1260,
        )
finish("collar_check")

begin(2220, 1260)
title("薇莉瑟   /   双眼与表情", "正面   /   斜侧面   /   闭眼")
for x, y, labeltext, src, cx, cy, ratio in [
    (560, 420, "五官设定", "concept/face.jpeg", 395, 537, 2.58),
    (1660, 420, "模型正面", "preview/straight.jpg", 420, 432, 1.34),
    (560, 964, "模型斜侧面", "preview/tilt.jpg", 354, 443, 1.47),
    (
        1660,
        964,
        "模型闭眼  ·  眼片高度 0.1%",
        "preview/blink_closed.jpg",
        720,
        780,
        1.7,
    ),
]:
    label(x, y - 247, labeltext, 34, ink)
    tile(src, x, y, 1030, 404, cx, cy, ratio)
finish("eyes")
