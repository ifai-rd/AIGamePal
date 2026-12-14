-- 落地走路用的地面高度（站长 12-14：不一定一直飘着，能下地走路更好）。
--   1. 玩家脚底高度：玩家位置 − 胶囊体半高。半高只在换角色时读一次，平时不多调引擎。
--   2. 精灵脚下的地面：每 GroundTraceEvery 秒（默认 0.2）从精灵头顶往下打一条射线，台阶、坡、坑都能跟上。
--      射线调用出错两次就不再打，只用玩家脚底高度（平地照样能走）。
-- 每帧平均不到 0.1 次引擎调用。
local U = require("util")

local Ground = {}
Ground.__index = Ground

function Ground.new(cfg)
    return setmetatable({ cfg = cfg, half = nil, pawnAddr = nil, nextTrace = 0, groundZ = nil, traceFails = 0,
        lastHit = false }, Ground)
end

-- 玩家胶囊体半高（读不到就用 90cm，一般人形角色差不多）
function Ground:halfHeight(pawn)
    local addr = U.addr(pawn)
    if self.half and addr == self.pawnAddr then return self.half end
    self.pawnAddr = addr
    local cap = U.field(pawn, "CapsuleComponent")
    local h = U.valid(cap) and U.num(U.call(cap, "GetScaledCapsuleHalfHeight")) or nil
    self.half = (h and h > 10 and h < 400) and h or (self.cfg.GroundCapsuleHalf or 90)
    return self.half
end

-- 打一条向下的射线，返回地面高度或 nil
function Ground:trace(world, pawn, x, y, top, bottom)
    local ksl = U.find("/Script/Engine.Default__KismetSystemLibrary")
    if not ksl then return nil, "没有 KismetSystemLibrary" end
    local hit = {}
    local ok, r = pcall(function()
        return ksl:LineTraceSingle(world, { X = x, Y = y, Z = top }, { X = x, Y = y, Z = bottom }, 0, false, { pawn }, 0, hit,
            true, { R = 0, G = 0, B = 0, A = 0 }, { R = 0, G = 0, B = 0, A = 0 }, 0)
    end)
    if not ok then return nil, tostring(r) end
    if not r then return false end
    local p = U.vec(U.field(hit, "ImpactPoint")) or U.vec(U.field(hit, "Location"))
    if not p then return nil, "读不到落点" end
    return p.Z
end

-- 每帧调用。返回 玩家脚底高度, 精灵脚下的地面高度（没有就是 nil）
function Ground:update(now, world, pawn, ploc, petPos)
    local foot = ploc.Z - self:halfHeight(pawn)
    if self.cfg.GroundTrace ~= false and self.traceFails < 2 and petPos and now >= self.nextTrace then
        self.nextTrace = now + (self.cfg.GroundTraceEvery or 0.2)
        local z, err = self:trace(world, pawn, petPos.X, petPos.Y, foot + 90, foot - 160)
        if z == nil then
            self.traceFails = self.traceFails + 1
            self.groundZ = nil
            U.log("地面检测出错（" .. self.traceFails .. "/2，出错两次就只用角色脚底高度）：" .. tostring(err))
        elseif z == false then
            self.groundZ = false      -- 脚下是空的（悬崖、桥边）：别下地
        else
            self.groundZ = z
        end
    end
    if self.cfg.GroundTrace == false or self.traceFails >= 2 then return foot, nil end
    return foot, self.groundZ
end

return Ground
