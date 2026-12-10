"""飞行姿态、翅膀防抽帧、战斗防遮挡（纯数学，不需要游戏）。"""
import math
from test_lua import new_lua

RUN = r'''
cfg = require("config")
F = require("follow")
-- 按给定速度跑 secs 秒，返回：最后姿态、翅膀单帧最大转角、翅膀摆动峰峰值、最后输出
function runAt(speed, fps, secs, opts)
  opts = opts or {}
  local f = opts.f or F.new(cfg)
  local p = {X=0,Y=0,Z=0}
  local maxStep, lo, hi, prevW, out = 0, 1e9, -1e9, nil, nil
  for i=1, math.floor(fps*secs) do
    p = {X=p.X+speed/fps, Y=0, Z=0}
    local cam = {X=p.X-300, Y=0, Z=p.Z+60}
    out = f:step(1/fps, {player=p, playerVel={X=speed,Y=0,Z=0}, camYaw=0, camPitch=-10, camPos=cam,
                         fps=fps, combat=opts.combat})
    if i > fps*0.5 then
      if prevW then maxStep = math.max(maxStep, math.abs(out.wing-prevW)) end
      lo = math.min(lo, out.wing); hi = math.max(hi, out.wing)
    end
    prevW = out.wing
  end
  return f, out, maxStep, hi-lo
end
'''


def main():
    L = new_lua()
    L.execute(RUN)
    run = L.eval('runAt')
    # 1) 速度 → 姿态（实测：走 130~200，跑 500~630，冲刺 2300+）
    expect = {0: "hover", 160: "walk", 560: "run", 2500: "dash"}
    swing = {}
    for speed, gait in expect.items():
        for fps in (45, 60, 144):
            f, out, step, p2p = run(speed, fps, 3)
            assert out.gait == gait, (speed, fps, out.gait)
            assert step <= 30.01, (gait, fps, step)          # 一帧最多 30 度
            if fps == 60:
                swing[gait] = p2p
            print(f"{gait:5s} {fps:3d}fps 单帧最大转角={step:5.1f}° 峰峰值={p2p:5.1f}°")
    # 2) 跑动时翅膀幅度要大（1.1.1 只有约 27°），冲刺时收拢
    assert swing["run"] > 90, swing
    assert swing["walk"] > 80, swing
    assert swing["dash"] < 25, swing
    # 3) 滞回：在跑步门槛附近来回抖，姿态不频繁跳
    L.execute('''
      gf = F.new(cfg); changes = 0; local last = nil; local p={X=0,Y=0,Z=0}
      for i=1,600 do
        local sp = 280 + 25*math.sin(i*0.3)
        p = {X=p.X+sp/60,Y=0,Z=0}
        local o = gf:step(1/60, {player=p, playerVel={X=sp,Y=0,Z=0}, camYaw=0, fps=60})
        if last and o.gait ~= last then changes = changes + 1 end
        last = o.gait
      end''')
    assert L.eval('changes') <= 2, L.eval('changes')
    # 4) 战斗：缩小到 0.75、灯光变暗、往远离镜头的方向（+X）且更高
    f, calm, _, _ = run(0, 60, 1.5)
    f2, fight, _, _ = run(0, 60, 1.5, L.table_from({"combat": True}))
    assert abs(fight.scaleMul - 0.75) < 0.02 and abs(calm.scaleMul - 1) < 1e-6
    assert fight.glow < calm.glow * 0.5
    assert fight.target.X > calm.target.X + 40 and fight.target.Z > calm.target.Z + 40
    # 5) 防遮挡：站着不动绕圈 20 秒，和镜头正前方的夹角始终 ≥ 13°
    L.execute('''
      af = F.new(cfg); minAng = 180
      local p = {X=0,Y=0,Z=0}; local cam = {X=-300,Y=0,Z=60}
      local cy, cpit = 0, math.rad(-10)
      local fx, fy, fz = math.cos(cpit), 0, math.sin(cpit)
      for i=1,1200 do
        local o = af:step(1/60, {player=p, playerVel={X=0,Y=0,Z=0}, camYaw=0, camPitch=-10, camPos=cam, fps=60})
        if i > 120 then
          local t = o.target
          local dx,dy,dz = t.X-cam.X, t.Y-cam.Y, t.Z-cam.Z
          local d = math.sqrt(dx*dx+dy*dy+dz*dz)
          local ang = math.deg(math.acos((dx*fx+dy*fy+dz*fz)/d))
          if ang < minAng then minAng = ang end
        end
      end''')
    assert L.eval('minAng') >= 13, L.eval('minAng')
    # 6) 镜头贴脸时报告太近
    L.execute('''
      cf = F.new(cfg); local p={X=0,Y=0,Z=0}
      local o
      for i=1,30 do o = cf:step(1/60, {player=p, playerVel={X=0,Y=0,Z=0}, camYaw=0, camPos={X=-10,Y=60,Z=80}, fps=60}) end
      close = o.tooClose''')
    assert L.eval('close') is True
    print(f"峰峰值 {swing}；绕圈时离画面中心最小夹角 {L.eval('minAng'):.1f}°")
    print("PASS gaits")


if __name__ == "__main__":
    main()
