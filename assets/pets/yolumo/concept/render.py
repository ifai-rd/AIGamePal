"""用 Blender 从交付的 GLB 生成静态检查图。在角色目录中执行。"""

import math
import os
import sys

import bpy
from mathutils import Vector

bpy.ops.wm.read_factory_settings(use_empty=True)
bpy.ops.import_scene.gltf(filepath=os.path.abspath("yolumo.glb"))
sc = bpy.context.scene
sc.render.engine = "CYCLES"
sc.cycles.samples = 10
sc.cycles.use_denoising = True
sc.cycles.max_bounces = 4
sc.view_settings.view_transform = "Standard"
sc.world = bpy.data.worlds.new("Studio")
bg = sc.world.node_tree.nodes.get("Background")
bg.inputs[0].default_value = (1, 1, 1, 1)
bg.inputs[1].default_value = 0.57
sc.render.image_settings.file_format = "JPEG"
sc.render.image_settings.quality = 94
sc.render.image_settings.color_mode = "RGB"
sc.render.film_transparent = False
nodes = sc.world.node_tree.nodes
links = sc.world.node_tree.links
light = nodes.new("ShaderNodeLightPath")
add = nodes.new("ShaderNodeMath")
add.operation = "ADD"
add.inputs[1].default_value = 0.57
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


softbox((2, -2.7, 3.7), 63, 3.0)
softbox((-2, -1.5, 1.8), 16, 2)
softbox((1, 2.2, 2.9), 50, 2.4)
bpy.ops.object.camera_add()
cam = sc.camera = bpy.context.object
cam.data.type = "ORTHO"
quick = "--quick" in sys.argv
sc.render.resolution_percentage = 50 if quick else 100
if quick:
    sc.cycles.samples = 3
for name, deg in [
    ("front", 0),
    ("side", 90),
    ("back", 180),
    ("quarter", 35),
    ("face", 10),
]:
    face = name == "face"
    ang = math.radians(deg)
    center = (0, -0.19, 1.46) if face else (0, 0, 0.8)
    cam.location = Vector(center) + Vector(
        (4 * math.sin(ang), -4 * math.cos(ang), 0.18 if deg == 35 else 0)
    )
    aim(cam, center)
    cam.data.ortho_scale = 0.59 if face else 1.79
    sc.render.resolution_x = 1440 if face else 1200
    sc.render.resolution_y = 1080 if face else 1440
    sc.render.filepath = os.path.abspath(
        ("/tmp/yol_" if quick else "preview/") + name + ".jpg"
    )
    bpy.ops.render.render(write_still=True)

# 检查眨眼时的形状。只在内存里压眼片，不保存变形后的模型。
ob = next(o for o in sc.objects if o.type == "MESH")
me = ob.data
eye = {
    loop.vertex_index
    for loop, uv in zip(me.loops, me.uv_layers.active.data)
    if 0.18 < uv.uv.x < 0.38 and 0.04 < uv.uv.y < 0.19
}
assert len(eye) == 1146
low = min(me.vertices[i].co.z for i in eye)
high = max(me.vertices[i].co.z for i in eye)
pivot = low + 0.15 * (high - low)
rest = {i: me.vertices[i].co.z for i in eye}
for label, ratio in [("blink_default", 0.10), ("blink", 0.02)]:
    for i, z in rest.items():
        me.vertices[i].co.z = pivot + ratio * (z - pivot)
    me.update()
    sc.render.filepath = os.path.abspath(
        ("/tmp/yol_" if quick else "preview/") + label + ".jpg"
    )
    bpy.ops.render.render(write_still=True)
