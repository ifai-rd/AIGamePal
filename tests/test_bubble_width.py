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
