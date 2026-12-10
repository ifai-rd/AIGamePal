"""整活事件：血快空、喝药（含满血喝药）、摔落、摔死、原地打转、体力耗尽。用 lupa 跑游戏内 Lua。"""
import pathlib
from lupa import lua54

ROOT = pathlib.Path(__file__).resolve().parents[1]
SCRIPTS = ROOT / "game-mod/ue4ss/Mods/SpiritPal/Scripts"
L = lua54.LuaRuntime(unpack_returned_tuples=True)
L.execute(f'package.path = [[{SCRIPTS.as_posix()}/?.lua;]] .. package.path')
out = L.execute(r'''
_G.FindAllOf = function() return {} end
local T = 0
os.clock = function() return T end
local U = require("util"); U.log = function() end
local cfg = require("config")
local GS = require("gamestate")
local ev = {}
local g = GS.new(cfg, function(n, d) ev[#ev+1] = n .. (d and d.wasted and "(wasted)" or "") .. (d and d.fell and "(fell)" or "") end)
local function obj(t) t.IsValid = function() return true end; return t end
local P = {X=0, Y=0, Z=0}
local pawn = obj({ K2_GetActorLocation=function() return {X=P.X,Y=P.Y,Z=P.Z} end })
local attrs = obj({ Health={CurrentValue=1000}, MaxHealth={CurrentValue=1000}, Stamina={CurrentValue=100}, MaxStamina={CurrentValue=100} })
attrs.GetClass = function() return { ForEachProperty = function(_, fn)
  for _, n in ipairs({"Health","MaxHealth","Stamina","MaxStamina"}) do fn({ GetFName=function() return { ToString=function() return n end } end }) end
end } end
pawn.AttributeSetBase = attrs
local statics = { GetCurrentLevelName=function() return "MapA" end }
local function tick(h, dt) T = T + (dt or 0.5); if h then attrs.Health.CurrentValue = h end; g.nextBossScan = 1e9; g:update({pawn=pawn, world={}, statics=statics}) end

tick(1000); tick(820)             -- 小伤
tick(1000, 10)                    -- 八成血以上还回血：wasted
tick(90, 1)                        -- 掉到 9%：critical_hp
tick(600, 5)                       -- 喝药
attrs.Stamina.CurrentValue = 2; tick(nil, 1); attrs.Stamina.CurrentValue = 100; tick(nil, 1)
-- 摔下去
P.Z = 2000; tick(nil, 20); P.Z = 0; tick(nil, 1)
-- 摔死
P.Z = 3000; tick(nil, 10); P.Z = 0; tick(0, 1); tick(1000, 2)
-- 原地转圈：半径 6 米绕圈 130 秒
T = T + 20
for i = 1, 70 do P.X = 600 * math.cos(i * 0.6); P.Y = 600 * math.sin(i * 0.6); tick(nil, 2) end
-- 直线赶路不算
local before = #ev
for i = 1, 70 do P.X = P.X + 400; tick(nil, 2) end
local straight = #ev - before
return table.concat(ev, ",") .. "|" .. straight .. "|" .. tostring(g.attrs.stamina)
''')
events, straight, stamina = out.split("|")
print(events, straight, stamina)
for e in ["healed(wasted)", "critical_hp", "healed", "stamina_out", "fell", "player_died(fell)", "wandering"]:
    assert e in events.split(","), e
assert events.count("wandering") == 1, events
assert straight == "0", straight
assert stamina == "Stamina"
print("test_fun_events OK")
