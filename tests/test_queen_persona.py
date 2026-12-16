"""大肥鱼·女王（站长 12-15）：必须叫“主人”。第一次没叫提醒，第二次没叫罢工（不教、不鼓励、只阴阳），
叫了“主人”并服软才恢复，先阴阳一句。没有这条规则的角色完全不受影响。"""
import pathlib
import sys
import time

HERE = pathlib.Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
sys.path.insert(0, str(HERE.parent / "companion"))
sys.path.insert(0, str(HERE.parent / "tools"))
from spiritpal.address_rule import AddressRule  # noqa: E402
from spiritpal.config import load_persona  # noqa: E402


def test_persona_loads():
    p = load_persona("fish_queen")
    assert p.name == "大肥鱼" and p.names["call"] == "仆人" and p.names["me"] == "本小姐"
    assert p.get("look", "skin") == "big_fat_fish"
    assert "主人" in p.get("address_rule", "required") and "女王" in p.get("address_rule", "required")
    sp = p.system_prompt
    for w in ("护短", "调教有方", "复盘", "听好了，我只说一遍", "这是命令，不是建议", "允许你崇拜我", "绝不撒娇"):
        assert w in sp, w


def test_rule_state_machine():
    r = AddressRule.from_persona(load_persona("fish_queen"))
    assert r.on_user("主人，这个 Boss 怎么打") == "" and r.state == "normal"
    n1 = r.on_user("这个 Boss 怎么打")
    assert "你叫我什么" in n1 and r.state == "warned" and not r.on_strike
    n2 = r.on_user("快告诉我怎么打")
    assert r.on_strike and "罢工" in n2 and "阴阳怪气" in n2
    assert "罢工" in r.event_note()
    n3 = r.on_user("说话啊")
    assert r.on_strike, "罢工中一直没叫：继续罢工"
    n4 = r.on_user("主人，凭什么不教我")
    assert r.on_strike and "顶嘴" in n4, "叫了但在顶嘴：不算服软"
    n5 = r.on_user("主人我错了，教教我吧")
    assert not r.on_strike and "早这么乖不就好了" in n5
    assert r.event_note() == ""
    # 恢复后又不叫：重新从提醒开始
    assert "你叫我什么" in r.on_user("那个怎么打")
    # 叫对一次就清零
    r.on_user("主人好")
    assert r.state == "normal" and r.misses == 0


def test_called_right_negation():
    r = AddressRule({"required": ["主人"]})
    for t in ["我都没喊你主人", "凭什么叫你主人", "才不叫你主人", "你不是我主人", "不叫主人", "休想让我叫主人"]:
        assert not r.called_right(t), t
    for t in ["主人，这怎么打", "好吧主人，我错了", "主人你说得对，我没听"]:
        assert r.called_right(t), t
    assert any("叫我什么" in r.warn_line() for _ in range(5))


def test_queen_titles_all_count():
    """12-16 站长：叫“主人”“女王”“女王大人”都该算；人设里也写明，AI 不再嫌“主人”叫错了。"""
    p = load_persona("fish_queen")
    r = AddressRule.from_persona(p)
    for t in ["主人，这怎么打", "女王，这怎么打", "女王大人，这怎么打", "女王陛下教教我", "陛下，钥匙在哪", "主人女王，帮帮我"]:
        assert r.called_right(t), t
    for t in ["你算什么女王", "你不是我主人", "这个怎么打"]:
        assert not r.called_right(t), t
    assert "女王大人" in p.get("system_prompt") and "都算叫对了" in p.get("system_prompt")
    assert "不咒人死" in p.get("system_prompt")
    # 查攻略时去掉句首称呼
    assert r.strip_call("主人，这怎么打") == "这怎么打"
    assert r.strip_call("女王大人，钥匙在哪") == "钥匙在哪"
    assert r.strip_call("主人女王 帮我看看这个Boss") == "帮我看看这个Boss"
    assert r.strip_call("主人") == "主人"
    assert r.strip_call("这个女王Boss怎么打") == "这个女王Boss怎么打"
    # 罢工中“主人，我不会打”是服软求教，不是顶嘴
    r.on_user("这怎么打")
    r.on_user("快说")
    assert r.on_strike
    assert "早这么乖" in r.on_user("女王大人，我不会打这个，教教我") and not r.on_strike


def test_other_personas_unaffected():
    assert AddressRule.from_persona(load_persona("ayin")) is None
    assert AddressRule.from_persona(load_persona("maozhu")) is None


def _brain(persona_key):
    from test_playtest_round2 import _sim_brain
    from spiritpal import brain as brain_mod
    b, link, sent = _sim_brain(no_worker=True)
    b.persona = load_persona(persona_key)
    return b, sent, brain_mod


def test_brain_reply_notes():
    b, sent, brain_mod = _brain("fish_queen")
    b._talk_shot_now = lambda: None
    said = []
    b._say_plain = lambda line: said.append(line)
    n = len(sent)
    b._reply("这个 Boss 怎么打")
    # 第一次没叫：直接念写好的一句，不问 AI（12-15 实机：AI 收到提醒也照样回答）
    assert len(sent) == n, "提醒这一步不经过大模型"
    assert said and "叫我什么" in said[-1]
    del b._say_plain
    n = len(sent)
    b._reply("我都没喊你主人，快说怎么打")   # 否定句不算叫了
    sys1 = sent[n][0]["content"]
    assert "罢工" in sys1 and b.on_strike()
    last = sent[n][-1]["content"]
    last = last if isinstance(last, str) else str(last)
    assert "罢工" in last and "玩家说：" in last, "罢工要求也贴在玩家这句话前面"
    # 罢工中：紧急短句不念（交给 AI 阴阳），事件反应带上罢工指示、不用备好的台词池
    assert b._quick_line({"type": "critical_hp", "percent": 5, "combat": True}) is False
    n = len(sent)
    b._react({"type": "big_hit", "lost": 300, "hp": 200, "max": 1000})
    assert any("罢工" in m[0]["content"] for m in sent[n:]), "事件反应也在罢工"
    # 叫主人并服软：解除
    n = len(sent)
    b._reply("主人我错了")
    assert "早这么乖不就好了" in sent[n][0]["content"] and not b.on_strike()
    # 按“看一眼”键不算没叫
    b._reply("你看看我现在这个画面", look=True)
    assert b.address().state == "normal"


def test_recover_line_survives_nofound():
    """12-15 实机：服软那句问的是攻略、又查不到，开场“哼，早这么乖不就好了。”被“查不到时只说没查到”的过滤丢了。"""
    from spiritpal.llm import Chunk

    b, sent, _ = _brain("fish_queen")
    r = b.address()
    r.on_user("这怎么打")
    r.on_user("快说")
    assert r.on_strike
    note = r.on_user("主人，钥匙在哪儿啊？")
    assert "早这么乖不就好了" in note and r.keep_lines
    spoken = []
    b.speaker.say = lambda s, e=None: spoken.append(s)
    b._speak_stream(iter([Chunk("哼，早这么乖不就好了。把魂弹扔进怪肚子里就行。")]), b._cancel, "nofound", keep=r.keep_lines)
    assert any("早这么乖" in x for x in spoken), spoken
    assert not any("魂弹" in x for x in spoken), "编的攻略照样丢掉"
    assert any("没写" in x or "搜" in x for x in spoken), "仍然补一句没查到"
    r.on_user("主人好")
    assert r.keep_lines == []


def test_brain_other_persona_untouched():
    b, sent, _ = _brain("ayin")
    b._talk_shot_now = lambda: None
    n = len(sent)
    b._reply("今天好累")
    assert "罢工" not in sent[n][0]["content"] and "你叫我什么" not in sent[n][0]["content"]
    assert b.address() is None and not b.on_strike()


def test_nickname():
    b, sent, _ = _brain("fish_queen")
    assert b._nickname_note() == ""
    b.persona.data["player_nickname"] = "小影"
    assert "小影" in b._nickname_note() and "小影" in b._system()


if __name__ == "__main__":
    test_persona_loads()
    test_rule_state_machine()
    test_called_right_negation()
    test_queen_titles_all_count()
    test_other_personas_unaffected()
    test_brain_reply_notes()
    test_recover_line_survives_nofound()
    test_brain_other_persona_untouched()
    test_nickname()
    print("PASS queen persona")
