"""站长 12-12：打 Boss 时她一直跟着挡视线。进战斗默认就飞走（mod 默认值和设置页默认值要一致）。"""
import pathlib
import re
import sys

ROOT = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "companion"))


def test_default_is_fly_away():
    lua = (ROOT / "game-mod/ue4ss/Mods/SpiritPal/Scripts/config.lua").read_text(encoding="utf-8")
    assert re.search(r'CombatBehavior\s*=\s*"hide"', lua)
    assert re.search(r'BossBehavior\s*=\s*"hide"', lua)
    from spiritpal.settings_store import GAME_DEFAULTS
    assert GAME_DEFAULTS["CombatBehavior"] == "hide" and GAME_DEFAULTS["BossBehavior"] == "hide"
    main = (ROOT / "game-mod/ue4ss/Mods/SpiritPal/Scripts/main.lua").read_text(encoding="utf-8")
    assert 'cfg.CombatBehavior == "hide") and inCombat() then return "combat"' in main


if __name__ == "__main__":
    test_default_is_fly_away()
    print("test_combat_fly_away OK")
