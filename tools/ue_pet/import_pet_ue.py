"""在虚幻编辑器（命令行）里运行：把 rig_pet.py 导出的 .fbx 导入成骨骼模型 + 动作，建受光照材质，保存。

UnrealEditor-Cmd.exe ProjectPBZ.uproject -run=pythonscript -script="import_pet_ue.py <fbx> <Name>"

产出（都在 /Game/AIGamePal/<Name>/）：
  SK_<Name>（骨骼模型）、SK_<Name>_Skeleton、A_idle / A_walk / A_fly …（每段动作一个）、M_<Name>（材质）
最后打印 config.lua 要填的 PetAsset / PetAnims 两行。
材质：底色贴图 × Tint（颜色倍数，默认 1）→ 底色；Roughness 0.75、Specular 0.3（哑光，不发白）。
这几个是材质参数，游戏里可以再调。
"""
import sys

import unreal

fbx, name = sys.argv[1], sys.argv[2]
dest = f"/Game/AIGamePal/{name}"
eal = unreal.EditorAssetLibrary
tools = unreal.AssetToolsHelpers.get_asset_tools()
mel = unreal.MaterialEditingLibrary

if eal.does_directory_exist(dest):
    eal.delete_directory(dest)          # 重新打包时清掉旧的

task = unreal.AssetImportTask()
task.filename = fbx
task.destination_path = dest
task.destination_name = f"SK_{name}"
task.automated = True
task.replace_existing = True
task.save = True
opt = unreal.FbxImportUI()
opt.import_mesh = True
opt.import_as_skeletal = True
opt.mesh_type_to_import = unreal.FBXImportType.FBXIT_SKELETAL_MESH
opt.import_animations = True
opt.create_physics_asset = False
opt.import_materials = True
opt.import_textures = True
opt.skeletal_mesh_import_data.import_morph_targets = False
opt.skeletal_mesh_import_data.convert_scene = True
opt.anim_sequence_import_data.import_bone_tracks = True
opt.anim_sequence_import_data.animation_length = unreal.FBXAnimationLengthImportType.FBXALIT_EXPORTED_TIME
task.options = opt
tools.import_asset_tasks([task])

mesh = unreal.load_asset(f"{dest}/SK_{name}")
if not mesh:
    raise SystemExit("导入失败：没有生成 SK_" + name)


def assets_of(cls_name):
    out = []
    for a in eal.list_assets(dest, recursive=True, include_folder=False):
        d = eal.find_asset_data(a)
        if str(d.asset_class_path.asset_name) == cls_name:
            out.append(a.split(".")[0])
    return out


# 动作改名成 A_<动作名>（FBX 导入时叫 SK_<Name>_Anim_<动作名> 之类）
TAKES = ["idle", "walk", "flyfast", "fly", "hover", "talk", "stretch", "look", "spin", "hop", "wag", "wave", "scratch", "doze"]
anims = {}
for path in assets_of("AnimSequence"):
    base = path.rsplit("/", 1)[-1]
    low = base.lower()
    take = None
    for t in TAKES:     # flyfast 排在 fly 前面，先认长的
        if low.endswith("_" + t) or low.endswith("anim_" + t) or low == t:
            take = t
            break
    if take is None or take in anims:
        unreal.log_warning(f"认不出的动作：{base}")
        continue
    new = f"{dest}/A_{take}"
    if path != new:
        eal.rename_asset(path, new)
    anims[take] = new

# 受光照材质
textures = assets_of("Texture2D")
mat = tools.create_asset(f"M_{name}", dest, unreal.Material, unreal.MaterialFactoryNew())
tint = mel.create_material_expression(mat, unreal.MaterialExpressionVectorParameter, -600, 120)
tint.parameter_name = "Tint"
tint.default_value = unreal.LinearColor(1, 1, 1, 1)
mul = mel.create_material_expression(mat, unreal.MaterialExpressionMultiply, -250, 0)
if textures:
    tex = mel.create_material_expression(mat, unreal.MaterialExpressionTextureSampleParameter2D, -600, -100)
    tex.parameter_name = "BaseColorTex"
    tex.texture = unreal.load_asset(textures[0])
    mel.connect_material_expressions(tex, "RGB", mul, "A")
else:
    vc = mel.create_material_expression(mat, unreal.MaterialExpressionVertexColor, -600, -100)
    mel.connect_material_expressions(vc, "", mul, "A")
mel.connect_material_expressions(tint, "", mul, "B")
mel.connect_material_property(mul, "", unreal.MaterialProperty.MP_BASE_COLOR)
rough = mel.create_material_expression(mat, unreal.MaterialExpressionScalarParameter, -400, 250)
rough.parameter_name = "Roughness"
rough.default_value = 0.75
mel.connect_material_property(rough, "", unreal.MaterialProperty.MP_ROUGHNESS)
spec = mel.create_material_expression(mat, unreal.MaterialExpressionScalarParameter, -400, 350)
spec.parameter_name = "Specular"
spec.default_value = 0.3
mel.connect_material_property(spec, "", unreal.MaterialProperty.MP_SPECULAR)
mat.set_editor_property("used_with_skeletal_mesh", True)
mel.recompile_material(mat)

mats = mesh.get_editor_property("materials")
for m in mats:
    m.set_editor_property("material_interface", mat)
mesh.set_editor_property("materials", mats)
eal.save_directory(dest)

print(f"OK {dest}/SK_{name} 动作 {len(anims)} 段 贴图 {len(textures)} 张")
print(f'PetAsset = "{dest}/SK_{name}.SK_{name}",')
print("PetAnims = { " + ", ".join(f'{k} = "{v}.{v.rsplit("/", 1)[-1]}"' for k, v in sorted(anims.items())) + " },")
