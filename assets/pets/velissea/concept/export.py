"""在后台打开原工程后导出。仅合并内存中的副本，不写回源文件。"""

from pathlib import Path

import bpy

if not bpy.app.background or Path(bpy.data.filepath).name != "velissea.blend":
    raise RuntimeError("请用 Blender 后台模式打开 velissea.blend，再执行导出。")
sc = bpy.context.scene
face = sc.objects["脸部"]
mat = face.data.materials[0]
bpy.context.view_layer.objects.active = face
bpy.ops.object.select_all(action="DESELECT")
for obj in sc.objects:
    if obj.type in {"CURVE", "MESH"}:
        obj.select_set(True)
bpy.ops.object.convert(target="MESH")
# 将金属装饰原生曲线的局部 UV 映射到共用图集的金色色块。
for obj in bpy.context.selected_objects:
    if obj.get("swatch") != "gold":
        continue
    obj.data.materials.clear()
    obj.data.materials.append(mat)
    for loop in obj.data.uv_layers.active.data:
        u, v = loop.uv[:]
        if obj.name.startswith("金冠"):
            # 冠丝单独展开，截面的暗边和金色亮边沿着金属弧线延伸。
            loop.uv = ((380 + 396 * u) / 2048, 1 - (1560 + 94 * v) / 2048)
            continue
        loop.uv = (
            (1382 + 148 * (0.224 + 0.27 * v)) / 2048,
            1 - (1554 + 108 * (0.15 + 0.66 * u)) / 2048,
        )
bpy.ops.object.join()
obj = bpy.context.object
obj.name = obj.data.name = "Velissea"
obj.data.calc_loop_triangles()
print("三角形", len(obj.data.loop_triangles))
bpy.ops.export_scene.gltf(
    filepath=str(Path("velissea.glb").resolve()),
    export_format="GLB",
    use_selection=True,
    export_animations=False,
    export_skins=False,
    export_materials="EXPORT",
    export_image_format="AUTO",
)
