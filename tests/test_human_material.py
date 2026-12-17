"""人形宠物（有姿势表 pose_<名字>.lua）默认用 HumanMaterial；12-17 实机第四十六轮：默认 unlit 没生效，加日志查。"""
from test_uepet import FAKE, new_lua


def run(cfg_lua, pose=True):
    L = new_lua()
    L.execute(FAKE)
    return L.execute(r'''
package.loaded["pose_fish"] = %s
COMP.GetNumMaterials = function() return 1 end
COMP.GetMaterial = function() return nil end
local pet, note = require("uepet").build(FAKEBODY, %s)
return table.concat(LOGS, "\n"), note
''' % ("{ poses = {}, bones = {} }" if pose else "nil", cfg_lua))


def test_humanoid_defaults_to_human_material():
    logs, note = run('{ PetAsset = "/Game/P/SK_Fish.SK_Fish", PetAnimMode = "anim", HumanMaterial = "unlit" }')
    assert "姿势表 pose_fish：有 → 用 unlit" in logs, logs
    assert "不受光材质" in (note or "") + logs, (note, logs)


def test_petmaterial_overrides():
    logs, _ = run('{ PetAsset = "/Game/P/SK_Fish.SK_Fish", PetAnimMode = "anim", HumanMaterial = "unlit", PetMaterial = "keep" }')
    assert "材质选择：PetMaterial=keep" in logs, logs


def test_no_pose_table_logs_reason():
    logs, _ = run('{ PetAsset = "/Game/P/SK_Fish.SK_Fish", PetAnimMode = "anim", HumanMaterial = "unlit" }', pose=False)
    assert "姿势表 pose_fish：没有" in logs and "→ 用 nil" in logs, logs


if __name__ == "__main__":
    test_humanoid_defaults_to_human_material()
    test_petmaterial_overrides()
    test_no_pose_table_logs_reason()
    print("OK")
