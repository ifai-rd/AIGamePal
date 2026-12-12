"""#41：叫她少说 / 闭嘴，要真照做，不能嘴上答应。"""
import pathlib
import sys
import tempfile
import time

ROOT = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "companion"))
from spiritpal.brain import Brain  # noqa: E402
from spiritpal.config import load_config, load_persona  # noqa: E402
from spiritpal.llm import Chunk  # noqa: E402
from spiritpal.speaker import Speaker  # noqa: E402
from spiritpal.tts import NoTTS  # noqa: E402


class FakePlayer:
    playing = False
    on_level = None
    def stop(self): pass
    def play(self, a, r): return True


class Link:
    def state(self): return {"inGame": True, "sessionMinutes": 10, "deaths": 1}
    def connected(self): return True
    def __getattr__(self, name): return lambda *a, **k: None


class LLM:
    tools_supported = False
    provider = "ollama"
    def __init__(self): self.calls = 0
    def can_see(self): return False
    def stream(self, msgs, tools=None, max_tokens=0, temperature=None):
        self.calls += 1
        yield Chunk(text="【开心】这地方风景不错嘛。", done=True)


def make():
    spoken = []

    class UI:
        def subtitle(self, t, s): spoken.append(t)
        def speaking(self, on): pass
        def status(self, t): pass
        def user_text(self, t): pass

    cfg = load_config()
    sp = Speaker(NoTTS(), FakePlayer(), Link(), UI())
    llm = LLM()
    b = Brain(cfg, load_persona("ayin"), llm, None, Link(), sp, pathlib.Path(tempfile.mkdtemp()), UI())
    b.line_pool = False
    return b, llm, spoken


def settle(b, timeout=6):
    t = time.time()
    time.sleep(0.2)
    while (b.speaker.busy or not b._jobs.empty()) and time.time() - t < timeout:
        time.sleep(0.05)
    time.sleep(0.2)


def test_hush_really_stops_chatter():
    b, llm, spoken = make()
    b.user_said("你能不能闭嘴")
    settle(b)
    assert llm.calls == 0 and spoken and "安静" in spoken[-1], spoken
    assert b.hushed()
    n = len(spoken)
    b._last_spoke = b._last_ambient = b._user_last = 0      # 早就该找话了
    assert b._maybe_ambient() is False
    b.game_event({"type": "big_hit", "lost": 100, "hp": 900, "max": 1000})
    b.game_event({"type": "map_changed", "map": "X", "from": "Y"})
    settle(b)
    assert len(spoken) == n, spoken[n:]
    b.user_said("这个 Boss 怎么打")                         # 问她照样回答
    settle(b)
    assert llm.calls == 1
    b.user_said("好了，可以说话了")
    settle(b)
    assert not b.hushed()


def test_less_chatty_lowers_and_remembers():
    b, llm, spoken = make()
    got = []
    b.on_less_chatty = lambda: got.append(1) or "quiet"
    qs, ch = b.quiet_seconds, b.chattiness
    b.user_said("你能不能少说两句话？")
    settle(b)
    assert got == [1] and llm.calls == 0
    assert b.quiet_seconds >= max(qs, 90) and b.chattiness < ch
    assert "少说" in spoken[-1]


def test_not_triggered_by_questions():
    b, llm, spoken = make()
    b.user_said("怎么让那个 Boss 安静下来不放技能？我该怎么打它，躲哪边比较好")
    settle(b)
    assert llm.calls == 1 and not b.hushed()


if __name__ == "__main__":
    test_hush_really_stops_chatter()
    test_less_chatty_lowers_and_remembers()
    test_not_triggered_by_questions()
    print("test_hush OK")
