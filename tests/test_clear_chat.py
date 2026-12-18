"""12-18 站长：设置页加“清空聊天记录”。清聊天内容，留游戏记录；陪伴程序开着时也马上生效。"""
import json
import pathlib
import sys
import tempfile

ROOT = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "companion"))
sys.path.insert(0, str(ROOT / "tests"))
from test_map_names import make, settle  # noqa: E402
from spiritpal.chat_reset import clear_files, take_flag  # noqa: E402


def test_clear_files_keeps_game_records():
    d = pathlib.Path(tempfile.mkdtemp())
    (d / "memory_ayin.json").write_text(json.dumps({
        "facts": ["叫我老板"], "last_session": {"stuck": "彭猛"}, "total_deaths": 9,
        "boss_log": {"彭猛": {"deaths": 3}}, "prefs": {"no_spoilers": True}, "boss_names": {"X": "彭猛"}}), encoding="utf-8")
    assert clear_files(d) == 1
    data = json.loads((d / "memory_ayin.json").read_text(encoding="utf-8"))
    assert data["facts"] == [] and "last_session" not in data
    assert data["total_deaths"] == 9 and data["boss_log"] and data["prefs"]["no_spoilers"] and data["boss_names"]
    assert take_flag(d) and not take_flag(d)


def test_running_brain_forgets():
    b, g, spoken = make("PBZ_Xigu_WP", ["【开心】好，记住了。"])
    b.memory.remember("叫我老板")
    b.history.append({"role": "user", "content": "叫我老板"})
    b.memory.data["total_deaths"] = 5
    b.clear_chat()
    assert not b.history and b.memory.data["facts"] == [] and b.memory.data["total_deaths"] == 5
    saved = json.loads(b.memory.path.read_text(encoding="utf-8"))
    assert saved["facts"] == []
    settle(b)


def test_settings_page_has_button():
    src = (ROOT / "companion" / "spiritpal" / "settings_ui.py").read_text(encoding="utf-8")
    assert "清空聊天记录" in src and "box.clickedButton() is not yes" in src   # 先确认（深色弹窗）
    main = (ROOT / "companion" / "spiritpal" / "__main__.py").read_text(encoding="utf-8")
    assert "take_flag(APP_DIR)" in main and "clear_chat()" in main


if __name__ == "__main__":
    for k, f in list(globals().items()):
        if k.startswith("test_") and callable(f):
            f()
    print("test_clear_chat OK")
