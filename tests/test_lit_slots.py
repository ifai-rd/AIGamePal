"""受光材质版（12-18）：绑骨脚本写出法线/ARM 贴图，打包脚本按槽建材质实例。CI 没有 Blender 和虚幻，只查结构。"""
import ast
import pathlib

ROOT = pathlib.Path(__file__).resolve().parents[1]
RIG = (ROOT / "tools/ue_pet/rig_humanoid.py").read_text(encoding="utf-8")
IMP = (ROOT / "tools/ue_pet/import_pet_ue.py").read_text(encoding="utf-8")


def funcs(src):
    return {n.name for n in ast.walk(ast.parse(src)) if isinstance(n, ast.FunctionDef)}


def test_rig_writes_lit_maps():
    f = funcs(RIG)
    assert {"material_maps", "base_images", "export_lit_maps", "unlink_extra_maps", "replace_base", "_join_material_seams"} <= f
    assert "n[..., 1] = 1.0 - n[..., 1]" in RIG, "glTF 法线（OpenGL）要翻成虚幻的 DirectX"
    assert "for im in base_images():" in RIG, "只调底色图，法线和 ARM 不能被调暖白"
    assert "if export_lit_maps():" in RIG


def test_import_slot_materials():
    f = funcs(IMP)
    assert {"lit_slot_mi", "lit_import_tex", "lit_parent"} <= f
    tree = ast.parse(IMP)
    parents = next(ast.literal_eval(n.value) for n in tree.body
                   if isinstance(n, ast.Assign) and getattr(n.targets[0], "id", "") == "LIT_PARENTS")
    assert "MI_Hero_Hun_Young_Skin" in parents["skin"] and "*" in parents
    dry = next(ast.literal_eval(n.value) for n in tree.body
               if isinstance(n, ast.Assign) and getattr(n.targets[0], "id", "") == "LIT_DRY")
    assert {k for k, v in dry} == {"Wetness Min", "Wetness Max", "RainDrops | StaticDrops Intensity",
                                   "RainDrops | DrippingDrop Intensity"} and all(v == 0 for _, v in dry)
    assert 'setp(tx, "virtual_texture_streaming", True)' in IMP
