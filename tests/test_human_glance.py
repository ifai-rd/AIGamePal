"""人形宠物“看一眼”（12-16 实机第二十九轮）：她在角色右边，看一眼角色原来要整个人转 120~180°、露后背。
现在上身最多转 15°，头补上最多 30°；没有限制时（小精灵）还是原来的整个转过去。"""
import pathlib
from lupa import lua54

ROOT = pathlib.Path(__file__).resolve().parents[1]
SCRIPTS = ROOT / "game-mod/ue4ss/Mods/SpiritPal/Scripts"


def run(limit):
    L = lua54.LuaRuntime(unpack_returned_tuples=True)
    L.execute(f'package.path = [[{SCRIPTS.as_posix()}/?.lua;]] .. package.path')
    return L.execute(r'''
    local limit = ...
    local cfg = {}
    for k, v in pairs(require("config")) do cfg[k] = v end
    cfg.PerchDelay = 99999
    local gl = limit and { body = cfg.HumanGlanceBody, head = cfg.HumanGlanceHead } or nil
    local F = require("follow")
    local f = F.new(cfg)
    local function ad(a, b) local d = (b - a) % 360; if d > 180 then d = d - 360 end; return math.abs(d) end
    local p = {X = 0, Y = 0, Z = 0}
    for i = 1, 120 do
      p = {X = p.X + 10, Y = 0, Z = 0}
      f:step(1/60, {player = p, playerVel = {X = 600, Y = 0, Z = 0}, camYaw = 0, glanceLimit = gl})
    end
    local maxYaw, maxHead, headStep, prevH, nHead = 0, 0, 0, nil, 0
    for i = 1, 120 * 60 do
      local o = f:step(1/60, {player = p, playerVel = {X = 0, Y = 0, Z = 0}, camYaw = 0, glanceLimit = gl})
      if i > 240 then
        maxYaw = math.max(maxYaw, ad(o.yaw, 0))
        maxHead = math.max(maxHead, math.abs(o.glanceHead))
        if math.abs(o.glanceHead) > 5 then nHead = nHead + 1 end
        if prevH then headStep = math.max(headStep, math.abs(o.glanceHead - prevH)) end
        prevH = o.glanceHead
      end
    end
    -- 说话时转向角色，头不额外转
    local o
    for i = 1, 60 do o = f:step(1/60, {player = p, playerVel = {X = 0, Y = 0, Z = 0}, camYaw = 0, glanceLimit = gl, talking = true}) end
    return maxYaw, maxHead, headStep, nHead, math.abs(o.glanceHead)
    ''', limit)


yaw, head, step, nh, talkHead = run(True)
print(f"人形：身体最大偏离角色朝向 {yaw:.0f}°，头最大 {head:.0f}°，头单帧最大 {step:.2f}°，转头帧数 {nh}，说话时头 {talkHead:.1f}°")
# 平时朝向本身会朝镜头侧偏一点（IdleTurnToCamera），所以身体上限 = 那一点 + 15
assert yaw < 70, "看一眼时不能整个人转过去露后背"
assert nh > 0 and head <= 30.01, "看一眼要由头补上，且头不超过 30°"
assert step < 2.5, "头要慢慢转，不能跳"
assert talkHead < 3, "说话时头不额外转"

yaw0, head0, _, _, _ = run(False)
print(f"小精灵（无限制）：身体最大 {yaw0:.0f}°，头 {head0:.0f}°")
assert yaw0 > yaw + 30 and head0 == 0
print("PASS human glance")
