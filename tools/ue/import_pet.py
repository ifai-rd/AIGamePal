"""在 UE 编辑器（命令行）里运行：导入 fbx 成 StaticMesh，建一个用贴图或顶点色的材质，保存。
UnrealEditor-Cmd.exe ProjectPBZ.uproject -run=pythonscript -script="import_pet.py <fbx> <Name>"
"""
import sys

import unreal

fbx, name = sys.argv[1], sys.argv[2]
dest = f"/Game/AIGamePal/{name}"
tools = unreal.AssetToolsHelpers.get_asset_tools()
mel = unreal.MaterialEditingLibrary

task = unreal.AssetImportTask()
task.filename = fbx
task.destination_path = dest
task.destination_name = f"SM_{name}"
task.automated = True
task.replace_existing = True
task.save = True
opt = unreal.FbxImportUI()
opt.import_mesh = True
opt.import_as_skeletal = False
opt.import_materials = True
opt.import_textures = True
opt.static_mesh_import_data.combine_meshes = True
opt.static_mesh_import_data.generate_lightmap_u_vs = False
opt.static_mesh_import_data.auto_generate_collision = False
opt.static_mesh_import_data.vertex_color_import_option = unreal.VertexColorImportOption.REPLACE
task.options = opt
tools.import_asset_tasks([task])

mesh = unreal.load_asset(f"{dest}/SM_{name}")
if not mesh:
    raise SystemExit("导入失败")

# 找导入进来的贴图；有就用贴图，没有就用顶点色
textures = [a for a in unreal.EditorAssetLibrary.list_assets(dest, recursive=True) if "Texture" in str(unreal.EditorAssetLibrary.find_asset_data(a).asset_class_path.asset_name)]
mat = tools.create_asset(f"M_{name}", dest, unreal.Material, unreal.MaterialFactoryNew())
if textures:
    tex = unreal.load_asset(textures[0])
    node = mel.create_material_expression(mat, unreal.MaterialExpressionTextureSample, -400, 0)
    node.texture = tex
    mel.connect_material_property(node, "RGB", unreal.MaterialProperty.MP_BASE_COLOR)
else:
    node = mel.create_material_expression(mat, unreal.MaterialExpressionVertexColor, -400, 0)
    mel.connect_material_property(node, "", unreal.MaterialProperty.MP_BASE_COLOR)
rough = mel.create_material_expression(mat, unreal.MaterialExpressionConstant, -400, 200)
rough.r = 0.7
mel.connect_material_property(rough, "", unreal.MaterialProperty.MP_ROUGHNESS)
mel.recompile_material(mat)
for i in range(mesh.get_num_sections(0)):
    mesh.set_material(i, mat)
unreal.EditorAssetLibrary.save_directory(dest)
print(f"OK {dest}/SM_{name} textures={len(textures)}")
