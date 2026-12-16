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
    assert 80 < lo and hi < 160, ("在肩膀外侧，不在头顶", lo, hi)
    assert hi - lo < 50, ("只是轻轻浮动，不绕圈", lo, hi)
    print(f"站定 30 秒：离角色 {lo:.0f}～{hi:.0f}，不落肩")


def _run_z(L, zfun, secs=6, clear=None):
    return L.execute(r'''
    local zfun, secs, clear = ...
    local cfg = require("config")
    local F = require("follow")
    local f = F.new(cfg)
    local lo, hi, out = 1e9, -1e9, nil
    local n = math.floor(60 * secs)
    for i = 1, n do
      local t = i / 60
      local p = {X = 200 * t, Y = 0, Z = zfun(t)}
      local vz = (zfun(t) - zfun(t - 1/60)) * 60
      out = f:step(1/60, {player=p, playerVel={X=200,Y=0,Z=vz}, camYaw=0, camPitch=-10,
                          camPos={X=p.X-300,Y=0,Z=60}, fps=60, clear=clear})
      if i > n / 2 then lo = math.min(lo, out.pos.Z); hi = math.max(hi, out.pos.Z) end
    end
    local dy = out.pos.Y
    return hi - lo, dy, out.pos.Z - zfun(secs)
    ''', zfun, secs, clear)


def test_height_does_not_follow_hops_and_bumps():
    """角色一跳一跳、走石子路高度抖，她在空中不跟着颠。"""
    L = new_lua()
    flat, _, _ = _run_z(L, L.eval("function(t) return 0 end"))
    bumps, _, _ = _run_z(L, L.eval("function(t) return 6 * math.sin(t * 25) + 4 * math.sin(t * 41) end"))
    hops, _, _ = _run_z(L, L.eval("function(t) local k = (t % 1.2) / 0.6; return k < 1 and 60 * math.sin(k * math.pi) or 0 end"))
    assert bumps - flat < 4, (flat, bumps)
    assert hops - flat < 25, (flat, hops)
    print(f"高度起伏：平地 {flat:.1f}，石子路 {bumps:.1f}，一直蹦 {hops:.1f}（厘米）")


def test_follows_down_a_slope_and_up_stairs():
    """冲下坡（12-16 实机：她停在高处两三米下不来）、上台阶都要跟过去。"""
    L = new_lua()
    _, _, base = _run_z(L, L.eval("function(t) return 0 end"), 8)
    _, _, down = _run_z(L, L.eval("function(t) return t < 1 and -250 * t or -250 end"), 8)
    _, _, up = _run_z(L, L.eval("function(t) return math.min(t, 3) * 60 end"), 8)
    assert abs(down - base) < 20, (base, down)
    assert abs(up - base) < 20, (base, up)


def test_keeps_up_on_real_stairs():
    """12-16 第十五轮实机：台阶一级一级往上（每级很快升 18 厘米），她一直比肩膀低。
    台阶不能当成跳跃冻住高度，要边走边跟上去。"""
    L = new_lua()
    lag = L.execute(r'''
    local cfg = require("config"); local F = require("follow"); local f = F.new(cfg)
    local function stairs(t)
      local k = math.floor(t / 0.25); local r = (t % 0.25) / 0.05
      return (k + math.min(r, 1)) * 18
    end
    local worst = 0
    for i = 1, 60 * 4 do
      local t = i / 60
      local z = stairs(t)
      local vz = (z - stairs(t - 1/60)) * 60
      local p = {X = 150 * t, Y = 0, Z = z}
      local out = f:step(1/60, {player=p, playerVel={X=150,Y=0,Z=vz}, camYaw=0, camPitch=-10,
                                camPos={X=p.X-300,Y=0,Z=60}, fps=60})
      if t > 1 then worst = math.max(worst, (z + 60) - out.pos.Z) end
    end
    return worst
    ''')
    assert lag < 55, ("上台阶时落后太多", lag)
    print(f"上台阶：最多比平时低 {lag:.0f} 厘米")


def test_keeps_up_running_up_long_stairs():
    """一直往上跑（竖直速度一直很大但不是抛物线），不能当成跳冻住高度。"""
    L = new_lua()
    lag = L.execute(r'''
    local cfg = require("config"); local f = require("follow").new(cfg)
    local worst = 0
    for i = 1, 60 * 4 do
      local t = i / 60; local z = math.min(t, 3) * 300
      local p = {X = 300 * t, Y = 0, Z = z}
      f:step(1/60, {player=p, playerVel={X=300,Y=0,Z=(t < 3) and 300 or 0}, camYaw=0, camPitch=-10,
                    camPos={X=p.X-300,Y=0,Z=60}, fps=60})
      if t > 1 and t < 3 then worst = math.max(worst, z - f.zRef) end
    end
    return worst
    ''')
    assert lag < 80, ("一直往上跑时高度冻住了", lag)


def test_pulls_in_when_blocked():
    L = new_lua()
    _, free, _ = _run_z(L, L.eval("function(t) return 0 end"), 4)
    _, blocked, _ = _run_z(L, L.eval("function(t) return 0 end"), 4, 0.3)
    assert abs(blocked) < abs(free) * 0.6, (free, blocked)


if __name__ == "__main__":
    test_float_is_default_and_stays_near()
    test_height_does_not_follow_hops_and_bumps()
    test_follows_down_a_slope_and_up_stairs()
    test_keeps_up_on_real_stairs()
    test_keeps_up_running_up_long_stairs()
    test_pulls_in_when_blocked()
    print("ok")
