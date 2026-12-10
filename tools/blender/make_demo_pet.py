"""示例：用脚本“捏”一只原创宠物——灯笼猫“团团”，导出成跟 AI 生成工具一样的带贴图 .glb。

它做的事和网上的“图片变 3D”工具输出的东西一模一样（一整块高面数网格 + 一张贴图），
所以可以拿来当 pet_prep.py 的测试样本，也可以直接当成一个可用的宠物。

用法（Blender 4.2 及以上，不用打开界面）：
    blender -b -P tools/blender/make_demo_pet.py -- 输出.glb
"""
import math
import sys

import bpy
from mathutils import Vector

args = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else sys.argv[1:]
out = args[0] if args else "tuantuan_raw.glb"

bpy.ops.wm.read_factory_settings(use_empty=True)


def ball(name, loc, scale, rot=(0, 0, 0)):
    bpy.ops.mesh.primitive_uv_sphere_add(segments=40, ring_count=24, location=loc, rotation=rot)
    o = bpy.context.object
    o.name = name
    o.scale = scale
    return o


def cone(name, loc, r, depth, rot):
    bpy.ops.mesh.primitive_cone_add(vertices=32, radius1=r, radius2=r * 0.12, depth=depth, location=loc, rotation=rot)
    o = bpy.context.object
    o.name = name
    return o


# 朝向约定：脸朝 -Y，头顶朝 +Z（Blender 的“前视图”看到的就是脸）。单位：米，整只大约 0.5 米高。
parts = [
    ball("body", (0, 0.03, 0.14), (0.15, 0.17, 0.135)),
    ball("head", (0, -0.07, 0.31), (0.135, 0.12, 0.115)),
    ball("cheekL", (0.075, -0.13, 0.27), (0.06, 0.05, 0.045)),
    ball("cheekR", (-0.075, -0.13, 0.27), (0.06, 0.05, 0.045)),
    cone("earL", (0.075, -0.06, 0.42), 0.05, 0.1, (math.radians(-8), math.radians(22), 0)),
    cone("earR", (-0.075, -0.06, 0.42), 0.05, 0.1, (math.radians(-8), math.radians(-22), 0)),
    ball("pawFL", (0.07, -0.1, 0.03), (0.045, 0.055, 0.035)),
    ball("pawFR", (-0.07, -0.1, 0.03), (0.045, 0.055, 0.035)),
    ball("pawBL", (0.09, 0.12, 0.035), (0.05, 0.06, 0.04)),
    ball("pawBR", (-0.09, 0.12, 0.035), (0.05, 0.06, 0.04)),
]
# 尾巴：从屁股往后上方弯起来，尾巴尖挂一个小灯笼
for i in range(9):
    t = i / 8
    ang = math.radians(10 + 120 * t)
    y = 0.17 + 0.13 * math.sin(ang)
    z = 0.1 + 0.18 * (1 - math.cos(ang)) + 0.05 * t
    parts.append(ball(f"tail{i}", (0, y, z), (0.032 - 0.008 * t,) * 3))
parts.append(ball("lantern", (0, 0.28, 0.42), (0.055, 0.055, 0.065)))

bpy.ops.object.select_all(action="DESELECT")
for o in parts:
    o.select_set(True)
bpy.context.view_layer.objects.active = parts[0]
bpy.ops.object.join()
pet = bpy.context.object
pet.name = "Tuantuan"
bpy.ops.object.transform_apply(location=True, rotation=True, scale=True)

# 体素重建：把拼起来的球融成一整块光滑的皮（AI 生成工具输出的就是这种一整块的网格）
pet.data.remesh_voxel_size = 0.0045
bpy.ops.object.voxel_remesh()
sm = pet.modifiers.new("smooth", "CORRECTIVE_SMOOTH")
sm.iterations = 6
bpy.ops.object.modifier_apply(modifier="smooth")

# 再加几块漂浮的小碎片（AI 生成时常见的“垃圾”），测试清理步骤
for i, p in enumerate([(0.25, -0.2, 0.5), (-0.22, 0.2, 0.05)]):
    bpy.ops.mesh.primitive_ico_sphere_add(radius=0.008, location=p)
    bpy.context.object.name = f"junk{i}"
bpy.ops.object.select_all(action="DESELECT")
for o in bpy.data.objects:
    o.select_set(True)
bpy.context.view_layer.objects.active = pet
bpy.ops.object.join()

# ---------------------------------------------------------------- 上色：按位置算每个顶点的颜色
CREAM = (1.0, 0.74, 0.45)
WHITE = (1.0, 0.96, 0.9)
PINK = (1.0, 0.62, 0.62)
DARK = (0.08, 0.06, 0.07)
STRIPE = (0.86, 0.48, 0.24)
LANTERN = (0.92, 0.2, 0.16)
GOLD = (1.0, 0.82, 0.3)


def mix(a, b, t):
    t = max(0.0, min(1.0, t))
    return tuple(x + (y - x) * t for x, y in zip(a, b))


def color_at(v: Vector):
    x, y, z = v
    c = CREAM
    # 肚子、口鼻、爪子白色
    if (y < -0.05 and z < 0.2) or (z < 0.05) or (y < -0.17 and 0.22 < z < 0.29):
        c = WHITE
    # 背上和脑门的条纹
    if y > 0.0 and z > 0.17 and math.sin(y * 95) > 0.35 and abs(x) < 0.11:
        c = STRIPE
    if -0.12 < y < -0.02 and z > 0.37 and abs(x) < 0.03 and math.sin(z * 200) > 0:
        c = STRIPE
    # 耳朵里面粉色
    if z > 0.43 and y < -0.075 and 0.035 < abs(x) < 0.12:
        c = PINK
    # 眼睛（带一个小高光）、鼻子、腮红
    for sx in (1, -1):
        e = Vector((0.05 * sx, -0.18, 0.315))
        d = (Vector((x, y * 0.7, z)) - Vector((e.x, e.y * 0.7, e.z))).length
        if d < 0.022 and y < -0.12:
            c = DARK
            if (Vector((x, y, z)) - (e + Vector((0.008 * sx, 0, 0.009)))).length < 0.007:
                c = WHITE
        if (Vector((x, y, z)) - Vector((0.085 * sx, -0.165, 0.27))).length < 0.02:
            c = mix(c, PINK, 0.8)
    if (Vector((x, y, z)) - Vector((0, -0.19, 0.285))).length < 0.012:
        c = PINK
    # 灯笼：红身金边
    lv = Vector((x, y, z)) - Vector((0, 0.28, 0.42))
    if lv.length < 0.075:
        c = GOLD if abs(lv.z) > 0.045 else LANTERN
    return c


mesh = pet.data
attr = mesh.color_attributes.new("Col", "BYTE_COLOR", "CORNER")
for loop in mesh.loops:
    col = color_at(mesh.vertices[loop.vertex_index].co)
    attr.data[loop.index].color = (*col, 1.0)

# ---------------------------------------------------------------- 把顶点色“烤”成一张贴图（模仿 AI 工具的输出）
bpy.ops.object.select_all(action="DESELECT")
pet.select_set(True)
bpy.context.view_layer.objects.active = pet
bpy.ops.object.mode_set(mode="EDIT")
bpy.ops.mesh.select_all(action="SELECT")
bpy.ops.uv.smart_project(angle_limit=math.radians(66), island_margin=0.004)
bpy.ops.object.mode_set(mode="OBJECT")

img = bpy.data.images.new("tuantuan_tex", 1024, 1024)
mat = bpy.data.materials.new("Tuantuan")
mat.use_nodes = True
nt = mat.node_tree
bsdf = nt.nodes["Principled BSDF"]
vc = nt.nodes.new("ShaderNodeVertexColor")
vc.layer_name = "Col"
nt.links.new(vc.outputs["Color"], bsdf.inputs["Base Color"])
bsdf.inputs["Roughness"].default_value = 0.8
tex = nt.nodes.new("ShaderNodeTexImage")
tex.image = img
nt.nodes.active = tex
pet.data.materials.clear()
pet.data.materials.append(mat)

scene = bpy.context.scene
scene.render.engine = "CYCLES"
scene.cycles.device = "CPU"
scene.cycles.samples = 1
scene.render.bake.use_pass_direct = False
scene.render.bake.use_pass_indirect = False
scene.render.bake.margin = 4
bpy.ops.object.bake(type="DIFFUSE", pass_filter={"COLOR"})

# 换成贴图材质，删掉顶点色
nt.links.new(tex.outputs["Color"], bsdf.inputs["Base Color"])
nt.nodes.remove(vc)
mesh.color_attributes.remove(mesh.color_attributes["Col"])
img.pack()

bpy.ops.export_scene.gltf(filepath=out, export_format="GLB", export_apply=True)
print(f"已导出 {out}：{len(mesh.polygons)} 个面")
