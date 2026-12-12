"""回看画面：道具说明刚点掉，按说话键时把几秒前那张一起给她看（站长 12-12）。"""
import pathlib
import sys
import time

import numpy as np

HERE = pathlib.Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
sys.path.insert(0, str(HERE.parent / "companion"))
sys.path.insert(0, str(HERE.parent / "tools"))
from spiritpal import vision  # noqa: E402
from spiritpal.llm import LLM  # noqa: E402


def frame(level, popup=False):
    a = np.full((180, 320, 3), level, dtype=np.uint8)
    if popup:
        a[40:140, 80:240] = 250   # 屏幕中间一块亮的“道具说明”
    return a


def test_pick_most_different():
    r = vision.RecentScreens(every=2, keep=10)
    now = 1000.0
    r.add(("OLD_PLAIN", vision.thumb(frame(60))), now - 9)
    r.add(("POPUP", vision.thumb(frame(60, popup=True))), now - 5)
    r.add(("PLAIN", vision.thumb(frame(60))), now - 2)
    r.add(("TOO_OLD", vision.thumb(frame(255))), now - 30)   # 超过 10 秒的会被扔掉
    got = r.pick(vision.thumb(frame(60)), now)
    assert got and got[0] == "POPUP" and abs(got[1] - 5) < 1e-6, got
    # 画面一直没怎么变：不挑（不多给一张）
    r2 = vision.RecentScreens()
    r2.add(("SAME", vision.thumb(frame(60))), now - 4)
    assert r2.pick(vision.thumb(frame(62)), now) is None
    # 不到 1 秒前的不算“刚才”
    r3 = vision.RecentScreens()
    r3.add(("JUST", vision.thumb(frame(60, popup=True))), now - 0.3)
    assert r3.pick(vision.thumb(frame(60)), now) is None
    # 太旧的已经清掉
    assert all(f[1] != "TOO_OLD" for f in r._frames)


def test_loop_only_when_allowed():
    on = {"v": False}
    n = {"grabs": 0}

    def grab():
        n["grabs"] += 1
        return ("X", vision.thumb(frame(10)))

    r = vision.RecentScreens(every=0.02, keep=10, should_run=lambda: on["v"], grab=grab)
    r.start()
    time.sleep(0.15)
    assert n["grabs"] == 0, "不在游戏里 / 模型看不了图时不截"
    on["v"] = True
    time.sleep(0.15)
    assert n["grabs"] > 0 and len(r._frames) > 0
    on["v"] = False
    time.sleep(0.1)
    assert len(r._frames) == 0, "离开游戏就把留着的画面清掉"
    r.stop()


def test_with_image_many():
    m = [{"role": "system", "content": "s"}, {"role": "user", "content": "这是什么"}]
    o = LLM.with_image(m, ["A", "B"], "ollama")
    assert o[-1]["images"] == ["A", "B"] and "images" not in m[-1]
    o = LLM.with_image(m, ["A", "B"], "openai")
    parts = o[-1]["content"]
    assert parts[0]["text"] == "这是什么" and [p["image_url"]["url"][-1] for p in parts[1:]] == ["A", "B"]
    assert LLM.with_image(m, "A", "ollama")[-1]["images"] == ["A"]
    assert "images" not in LLM.with_image(m, [], "ollama")[-1]


def test_brain_attaches_earlier_frame():
    from test_playtest_round2 import _sim_brain
    b, link, sent = _sim_brain(can_see=True, no_worker=True)
    old = vision.grab_screen_with_thumb
    vision.grab_screen_with_thumb = lambda side=1024: ("NOW", "ok", vision.thumb(frame(60)))
    try:
        b.screens = vision.RecentScreens()
        b.screens.add(("POPUP", vision.thumb(frame(60, popup=True))), time.time() - 4)
        b.talk_key_down()
        b.user_said("刚才那个道具是干嘛的")
        job = sorted(b._jobs.queue)[-1][2][1]
        shot = job[1]
        assert shot["imgs"] == ["POPUP", "NOW"] and shot["ago"] == 4, shot
        n = len(sent)
        b._reply(job[0], shot=shot)
        last = sent[n][-1]
        assert last.get("images") == ["POPUP", "NOW"], last
        assert "4 秒前" in last["content"] and "刚才那个" in last["content"]
        # 没有回看画面时还是一张
        b.screens = None
        b.talk_key_down()
        b.user_said("这是什么")
        assert sorted(b._jobs.queue)[-1][2][1][1] == "NOW"
    finally:
        vision.grab_screen_with_thumb = old


if __name__ == "__main__":
    test_pick_most_different()
    test_loop_only_when_allowed()
    test_with_image_many()
    test_brain_attaches_earlier_frame()
    print("PASS recent screens")
