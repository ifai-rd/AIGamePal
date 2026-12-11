"""站长实玩 1 小时（PR #24 评论）：找话题太密太重复、编“刚才打得帅”、残血说发呆、夹英文。"""
import sys, pathlib, time
from collections import deque
ROOT = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools"))
sys.path.insert(0, str(ROOT / "companion"))
from spiritpal.lines import english_words, themes_of, wrong_mood
from spiritpal import brain as brain_mod


def test_mood_checks():
    calm = {"_calm": True}
    assert wrong_mood("ambient", calm, "刚才那一拳打得真帅！")
    assert wrong_mood("ambient", calm, "上次你被怪物追得满地图乱飞")
    assert not wrong_mood("ambient", {"_calm": False}, "刚才那一拳打得真帅！")
    assert not wrong_mood("ambient", calm, "这地方风好大，走慢点看看风景。")
    assert themes_of("本萤可是江湖第一说书人") == ["自夸"]
    assert wrong_mood("ambient", {"_themes": ["死亡次数"]}, "今天还是零死亡，厉害！")
    assert not wrong_mood("ambient", {"_themes": ["死亡次数"]}, "前面那座桥看着不太结实。")
    assert english_words("咱们可是 undefeated 的无敌传说") == ["undefeated"]
    assert english_words("这个 Boss 的 BUFF 好烦") == []
    assert wrong_mood("big_hit", {}, "Ouch！挨了一下")


def test_ambient_backs_off():
    """一直没人理：找话题越来越稀，最长不超过 90 秒；不会一小时说 99 句。"""
    import sim_session
    try:
        r = sim_session.run(10, director=True, no_events=True)
    finally:
        brain_mod.time = time
    print("没事件 10 分钟：", {k: v for k, v in r.items() if k != "times"})
    assert r["lines"] <= 16, r          # 15 秒一句的话是 40 句
    assert r["max_gap"] <= 95, r


def test_no_idle_when_hurt():
    b = brain_mod.Brain.__new__(brain_mod.Brain)
    b._events = deque(maxlen=40)
    b.link = type("L", (), {"state": lambda s: {"hp": 100, "hpMax": 850}})()
    assert b._busy_fighting(time.time())          # 残血
    b.link = type("L", (), {"state": lambda s: {"hp": 800, "hpMax": 850}})()
    assert not b._busy_fighting(time.time())
    b._events.append((time.time() - 3, "big_hit"))
    assert b._busy_fighting(time.time())          # 3 秒前挨了重击


if __name__ == "__main__":
    test_mood_checks()
    test_no_idle_when_hurt()
    test_ambient_backs_off()
    print("test_playtest_hour OK")
