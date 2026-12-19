"""12-19 站长：两条双马尾像巨大的触手。原来每节比上一节慢 0.9 弧度，整条扭成 S 形；默认改成 0.15，整条一起荡、发梢慢一点。"""
import pathlib
from lupa import lua54

SCRIPTS = pathlib.Path(__file__).resolve().parents[1] / "game-mod/ue4ss/Mods/SpiritPal/Scripts"


def corr(lag):
    L = lua54.LuaRuntime(unpack_returned_tuples=True)
    L.execute(f'package.path = [[{SCRIPTS.as_posix()}/?.lua;]] .. package.path; FName = function(s) return s end')
    L.execute('M = require("uepet")')
    H = "nil" if lag is None else f"{{ lift = 0, waveLag = {lag} }}"
    a = [L.eval(f"M.flowQuat({{ kind = 'tail', k = 0, side = 1 }}, {t / 20}, 1, nil, {H}).X") for t in range(400)]
    b = [L.eval(f"M.flowQuat({{ kind = 'tail', k = 4, side = 1 }}, {t / 20}, 1, nil, {H}).X") for t in range(400)]
    ma, mb = sum(a) / len(a), sum(b) / len(b)
    num = sum((x - ma) * (y - mb) for x, y in zip(a, b))
    den = (sum((x - ma) ** 2 for x in a) * sum((y - mb) ** 2 for y in b)) ** 0.5
    return num / den


def test_tail_swings_as_one_by_default():
    assert corr(None) > 0.8, "默认：发根和发梢基本同向荡"
    assert corr(0.9) < 0, "旧的 0.9：发根和发梢反着摆，就是 S 形"
