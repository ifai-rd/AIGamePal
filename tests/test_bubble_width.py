"""气泡宽度兜底（12-17 实机第三十二轮）：她在画面右边时气泡右半边超出屏幕。按文字估宽度，再夹回屏幕里。"""
import pathlib
from lupa import lua54
ROOT = pathlib.Path(__file__).resolve().parents[1]
SCRIPTS = ROOT / "game-mod/ue4ss/Mods/SpiritPal/Scripts"

L = lua54.LuaRuntime(unpack_returned_tuples=True)
L.execute(f'package.path = [[{SCRIPTS.as_posix()}/?.lua;]] .. package.path')
B = L.execute('return (require("bubble"))')
est, clamp = B.estimateWidth, B.clampBubble
w = est("哼，仆人终于来了。", 20)
print("一行 9 个中文字估宽", w)
assert 260 < w < 300
w2 = est("短\n这一行比较长一些的中文", 20)
assert w2 > est("这一行比较长一些", 20)
assert est("abc", 20) < est("中文字", 20)
# 估出来的宽度夹回屏幕：她在最右边 1900，气泡右边不超出 1920
x, _ = clamp(1900, 500, w, 60, 1920, 1080)
assert x + w / 2 <= 1920 - 12 + 0.01
print("PASS bubble width")

# 12-17 第三十三轮：靠边还是被切。原因：屏幕大小、气泡大小是二维向量（没有 Z），用 U.vec 读永远是 nil，夹边从来没生效
U = L.execute('return (require("util"))')
v2 = L.table_from({"X": 1920, "Y": 1080})
assert U.vec(v2) is None, "U.vec 要求有 Z，读不了二维向量"
r = U.vec2(v2)
assert r is not None and r.X == 1920 and r.Y == 1080
src = (SCRIPTS / "bubble.lua").read_text(encoding="utf-8")
assert "U.vec(layout:GetViewportSize" not in src and "U.vec(U.call(self.border" not in src, "屏幕大小、气泡大小要用 U.vec2 读"
print("PASS bubble vec2")
