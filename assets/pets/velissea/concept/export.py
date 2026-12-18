"""在角色目录使用 Blender 后台模式从受光工程导出无骨骼网格和内嵌贴图。"""

from pathlib import Path

import bpy

model = bpy.context.scene.objects["Velissea"]
assert [m.name for m in model.data.materials] == ["Skin", "Hair", "Cloth", "Metal", "SkinBody"]
assert len(model.data.uv_layers) == 1
bpy.ops.object.select_all(action="DESELECT")
model.select_set(True)
bpy.context.view_layer.objects.active = model
bpy.ops.export_scene.gltf(
    filepath=str(Path("velissea.glb").resolve()),
    export_format="GLB",
    use_selection=True,
    export_animations=False,
    export_skins=False,
    export_materials="EXPORT",
    export_image_format="AUTO",
    export_tangents=True,
)
