-- SpiritPal 跟随运动学：纯数学，不碰任何 UE 对象，可离线测试。
-- 坐标系同 UE：X 前、Y 右、Z 上，单位厘米；Yaw 以度为单位，从 X 转向 Y。
local Follow = {}
Follow.__index = Follow

local sin, cos, rad, sqrt, abs, min, max, pi = math.sin, math.cos, math.rad, math.sqrt, math.abs, math.min, math.max, math.pi

local function clamp(v, lo, hi) return v < lo and lo or (v > hi and hi or v) end
local function lerp(a, b, t) return a + (b - a) * t end
local function len3(x, y, z) return sqrt(x * x + y * y + z * z) end

-- Unity 式 SmoothDamp（临界阻尼弹簧），对每个分量独立求解，帧率无关。
local function smoothDamp(cur, target, vel, smoothTime, maxSpeed, dt)
    smoothTime = max(0.0001, smoothTime)
    local omega = 2 / smoothTime
    local x = omega * dt
    local exp = 1 / (1 + x + 0.48 * x * x + 0.235 * x * x * x)
    local change = cur - target
    local maxChange = maxSpeed * smoothTime
    change = clamp(change, -maxChange, maxChange)
    local tgt = cur - change
    local temp = (vel + omega * change) * dt
    local newVel = (vel - omega * temp) * exp
    local out = tgt + (change + temp) * exp
    if (target - cur > 0) == (out > target) then
        out = target
        newVel = (out - target) / dt
    end
    return out, newVel
end
Follow.smoothDamp = smoothDamp

-- 角度平滑（处理 ±180 环绕）
local function angleDelta(a, b)
    local d = (b - a) % 360
    if d > 180 then d = d - 360 end
    return d
end
Follow.angleDelta = angleDelta

local MODES = { shoulder_right = true, shoulder_left = true, above = true }
Follow.MODES = { "shoulder_right", "shoulder_left", "above" }

function Follow.new(cfg)
    local self = setmetatable({}, Follow)
    self.cfg = cfg
    self.mode = MODES[cfg.Mode] and cfg.Mode or "shoulder_right"
    self.pos = nil                  -- {X,Y,Z}
    self.vel = { X = 0, Y = 0, Z = 0 }
    self.yaw, self.pitch, self.roll = 0, 0, 0
    self.t = 0
    self.idleTime = 0
    self.idleBlend = 0
    self.flapPhase = 0
    self.excite = 0                  -- 0..1，说话/情绪时拉高
    self.hop = 0                     -- 情绪小跳跃剩余时间
    self.squash = 0
    self.teleported = false
    return self
end

function Follow:setMode(mode)
    if MODES[mode] then self.mode = mode end
end

function Follow:cycleMode()
    for i, m in ipairs(Follow.MODES) do
        if m == self.mode then
            self.mode = Follow.MODES[i % #Follow.MODES + 1]
            return self.mode
        end
    end
    self.mode = Follow.MODES[1]
    return self.mode
end

function Follow:pulseHop() self.hop = 0.45 end

-- 计算目标锚点。input 字段：
--   player {X,Y,Z}, playerVel {X,Y,Z}, camYaw（度）, combat(bool), talking(bool)
function Follow:anchor(input)
    local c = self.cfg
    local yaw = rad(input.camYaw or 0)
    local fx, fy = cos(yaw), sin(yaw)          -- 镜头前方（水平）
    local rx, ry = -sin(yaw), cos(yaw)         -- 镜头右方
    local side, back, up = c.SideOffset, c.BackOffset, c.HeightOffset
    if self.mode == "shoulder_left" then side = -side
    elseif self.mode == "above" then side, back, up = 0, c.BackOffset * 0.3, c.HeightOffset + 70 end
    if input.combat then
        up = up + c.CombatExtraHeight
        back = back + c.CombatExtraBack
    end
    if input.talking then
        -- 说话时往镜头这侧靠一点，保证玩家看得到它
        back = back + 35
        side = side * 0.85
    end
    local p = input.player
    local ax = p.X + rx * side - fx * back
    local ay = p.Y + ry * side - fy * back
    local az = p.Z + up

    -- 移动时轻微领先，跟得更“灵”
    local v = input.playerVel or { X = 0, Y = 0, Z = 0 }
    ax = ax + v.X * c.LeadSeconds
    ay = ay + v.Y * c.LeadSeconds

    -- 站着不动一段时间后，切到绕着玩家飞的“8 字”巡游
    if self.idleBlend > 0.001 then
        local w = 2 * pi / c.IdleOrbitPeriod
        local a = self.t * w
        local R = c.IdleOrbitRadius
        local ox = R * sin(a)
        local oy = R * 0.55 * sin(2 * a)
        -- 以“肩膀锚点”为中心偏向玩家，绕玩家头部附近飞
        local cx = lerp(ax, p.X - fx * 20, 0.5)
        local cy = lerp(ay, p.Y - fy * 20, 0.5)
        local ix = cx + fx * ox + rx * oy
        local iy = cy + fy * ox + ry * oy
        local iz = az + 25 * sin(a * 1.5)
        ax = lerp(ax, ix, self.idleBlend)
        ay = lerp(ay, iy, self.idleBlend)
        az = lerp(az, iz, self.idleBlend)
    end
    return { X = ax, Y = ay, Z = az }
end

-- 每帧推进。返回 transform 结果表：
-- { pos, yaw, pitch, roll, wing (度), scale {X,Y,Z}, teleported(bool), glow(0..1) }
function Follow:step(dt, input)
    local c = self.cfg
    dt = clamp(dt, 0, 0.1)
    self.t = self.t + dt
    self.teleported = false

    local v = input.playerVel or { X = 0, Y = 0, Z = 0 }
    local speed = len3(v.X, v.Y, 0)
    if speed < c.IdleSpeedThreshold and not input.combat then
        self.idleTime = self.idleTime + dt
    else
        self.idleTime = 0
    end
    local wantIdle = (self.idleTime > c.IdleDelay and not input.talking) and 1 or 0
    self.idleBlend = self.idleBlend + (wantIdle - self.idleBlend) * min(1, dt * 1.2)

    local target = self:anchor(input)

    if not self.pos then
        self.pos = { X = target.X, Y = target.Y, Z = target.Z }
        self.teleported = true
    else
        local dx, dy, dz = target.X - self.pos.X, target.Y - self.pos.Y, target.Z - self.pos.Z
        if len3(dx, dy, dz) > c.TeleportDistance then
            self.pos = { X = target.X, Y = target.Y, Z = target.Z }
            self.vel = { X = 0, Y = 0, Z = 0 }
            self.teleported = true
        end
    end

    local smooth = lerp(c.SmoothTime, c.IdleSmoothTime, self.idleBlend)
    local maxSpeed = max(c.MaxSpeed, speed * 1.6)
    local p, vel = self.pos, self.vel
    local prevVX, prevVY = vel.X, vel.Y
    p.X, vel.X = smoothDamp(p.X, target.X, vel.X, smooth, maxSpeed, max(dt, 1e-4))
    p.Y, vel.Y = smoothDamp(p.Y, target.Y, vel.Y, smooth, maxSpeed, max(dt, 1e-4))
    p.Z, vel.Z = smoothDamp(p.Z, target.Z, vel.Z, smooth * 0.8, maxSpeed, max(dt, 1e-4))

    -- 情绪/说话的兴奋度
    local wantExcite = input.talking and 1 or (input.emoteExcite or 0)
    self.excite = self.excite + (wantExcite - self.excite) * min(1, dt * 4)

    -- 悬浮起伏 + 情绪跳跃
    local bob = sin(self.t * 2 * pi * c.BobHz) * c.BobAmplitude * (1 + self.excite * 0.5)
    local hopZ = 0
    if self.hop > 0 then
        local k = 1 - self.hop / 0.45
        hopZ = sin(k * pi) * 28
        self.hop = max(0, self.hop - dt)
    end

    -- 朝向：快速移动时朝运动方向；静止/说话时面向镜头（让玩家看到脸）
    local myspeed = len3(vel.X, vel.Y, 0)
    local camYaw = input.camYaw or 0
    local wantYaw
    if myspeed > 80 and not input.talking then
        wantYaw = math.deg(math.atan(vel.Y, vel.X))
    else
        wantYaw = camYaw + 180 -- 面朝镜头
    end
    local turn = min(1, dt * c.TurnRate)
    self.yaw = self.yaw + angleDelta(self.yaw, wantYaw) * turn

    -- 前倾/侧倾：按自身速度和加速度
    local fwdx, fwdy = cos(rad(self.yaw)), sin(rad(self.yaw))
    local rgtx, rgty = -fwdy, fwdx
    local ax, ay = (vel.X - prevVX) / max(dt, 1e-3), (vel.Y - prevVY) / max(dt, 1e-3)
    local fwdSpeed = vel.X * fwdx + vel.Y * fwdy
    local latAcc = ax * rgtx + ay * rgty
    local wantPitch = clamp(-fwdSpeed * 0.025, -c.MaxLean, c.MaxLean)
    local wantRoll = clamp(latAcc * 0.004, -c.MaxLean, c.MaxLean)
    self.pitch = self.pitch + (wantPitch - self.pitch) * min(1, dt * 6)
    self.roll = self.roll + (wantRoll - self.roll) * min(1, dt * 6)

    -- 扇翅膀：越快扇得越快，兴奋时也加快
    local hz = c.FlapHz + clamp(myspeed / 400, 0, 1) * c.FlapHzFast + self.excite * 1.5
    -- 防“抽帧感”：按当前帧率限制扇翅速度，保证每扇一下至少有 FlapMinFramesPerBeat 帧画面
    local fps = input.fps or (1 / max(dt, 1e-3))
    hz = min(hz, max(1.5, fps / (c.FlapMinFramesPerBeat or 9)))
    -- 频率变化时平滑过渡，避免翅膀突然加速
    self.flapHz = (self.flapHz or hz) + (hz - (self.flapHz or hz)) * min(1, dt * 4)
    hz = self.flapHz
    self.flapPhase = (self.flapPhase + dt * hz * 2 * pi) % (2 * pi)
    local wing = sin(self.flapPhase) * c.FlapAngle * (c.WingAmplitude or 1)

    -- 呼吸式缩放 + 说话时的“嘴巴”节奏（身体轻微挤压）
    local breathe = 1 + sin(self.t * 2 * pi * 0.35) * 0.025
    local talkSquash = input.talking and (math.abs(sin(self.t * 13)) * 0.06) or 0
    local s = 1 -- 整体大小由 Actor 缩放（config.Scale）负责，这里只做相对的呼吸/挤压
    local scale = { X = s * breathe * (1 + talkSquash * 0.5), Y = s * breathe * (1 + talkSquash * 0.5), Z = s * breathe * (1 - talkSquash) }

    local glow = clamp(0.65 + 0.35 * sin(self.t * 2 * pi * 0.5) * 0.5 + self.excite * 0.35, 0, 1.5)

    return {
        pos = { X = p.X, Y = p.Y, Z = p.Z + bob + hopZ },
        target = target,
        yaw = self.yaw, pitch = self.pitch, roll = self.roll,
        wing = wing, scale = scale, glow = glow,
        teleported = self.teleported, speed = myspeed, idle = self.idleBlend,
    }
end

return Follow
