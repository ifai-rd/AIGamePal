"""12-16 站长试玩：不要落肩（人形宠物会和角色穿模），站定时飘在身侧偏后轻轻浮动。"""
import sys, pathlib
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
from test_lua import new_lua


def test_float_is_default_and_stays_near():
    L = new_lua()
    r = L.execute(r'''
    local cfg = require("config")
    local F = require("follow")
    local f = F.new(cfg)
    local p = {X=0,Y=0,Z=0}
    local out
    local lo, hi = 1e9, -1e9
    local maxPerch = 0
    for i = 1, 60 * 30 do
      out = f:step(1/60, {player=p, playerVel={X=0,Y=0,Z=0}, camYaw=0, camPitch=-10,
                          camPos={X=-300,Y=0,Z=60}, fps=60})
      maxPerch = math.max(maxPerch, out.perch or 0)
      if i > 60 * 15 then
        local d = math.sqrt(out.pos.X ^ 2 + out.pos.Y ^ 2)
        lo, hi = math.min(lo, d), math.max(hi, d)
      end
    end
    return cfg.IdleStyle, maxPerch, lo, hi
    ''')
    style, perch, lo, hi = r
    assert style == "float"
    assert perch < 0.01, "默认不落肩"
    assert 30 < lo and hi < 120, (lo, hi)
    assert hi - lo < 50, ("只是轻轻浮动，不绕圈", lo, hi)
    print(f"站定 30 秒：离角色 {lo:.0f}～{hi:.0f}，不落肩")


if __name__ == "__main__":
    test_float_is_default_and_stays_near()
    print("ok")
