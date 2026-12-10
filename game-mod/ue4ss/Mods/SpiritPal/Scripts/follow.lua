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
    self.fps = 60                    -- 平滑后的帧率，用来限制扇翅频率
    self.gait = "hover"              -- hover / walk / run / dash
    self.gaitHold = 0
    self.combatBlend = 0             -- 0..1，进出战斗的平滑过渡
    self.pspeed = 0                  -- 平滑后的玩家速度
    self.g = nil                     -- 当前（混合中的）姿态参数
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

-- 不对称的扇翅波形：p 是一拍内的进度 0..1。前 down 段快速下拍（+1→-1），其余慢慢抬起（-1→+1）。
-- 两段在端点处速度都为 0，衔接平滑；下拍更快，看起来更有力。
function Follow.flapShape(p, down)
    down = clamp(down or 0.45, 0.2, 0.8)
    if p < down then return cos(pi * p / down) end
    return -cos(pi * (p - down) / (1 - down))
end

local GAIT_ORDER = { "hover", "walk", "run", "dash" }

-- 按玩家速度（带迟滞）选飞行姿态，并把参数平滑地混合过去。返回当前参数表。
function Follow:updateGait(dt, playerSpeed)
    local c = self.cfg
    local G = c.Gaits or {}
    self.pspeed = self.pspeed + (playerSpeed - self.pspeed) * min(1, dt * 8)
    local s, g = self.pspeed, self.gait
    local walk, run, dash = c.GaitWalkSpeed or 70, c.GaitRunSpeed or 280, c.GaitDashSpeed or 900
    self.gaitHold = max(0, self.gaitHold - dt)
    local want = g
    if playerSpeed > dash then want = "dash"        -- 冲刺用原始速度，反应要快
    elseif g == "dash" then
        if self.gaitHold <= 0 and s < dash * 0.78 then want = s > run and "run" or (s > walk and "walk" or "hover") end
    elseif g == "run" then
        if s < run * 0.78 then want = s > walk and "walk" or "hover" end
    elseif g == "walk" then
        if s > run then want = "run" elseif s < walk * 0.65 then want = "hover" end
    else
        if s > run then want = "run" elseif s > walk then want = "walk" end
    end
    if want ~= g then
        self.gait = want
        if want == "dash" then self.gaitHold = 0.3 end
    end
    local tgt = G[self.gait] or G.hover or { hz = 5.5, amp = 38, lift = 0, down = 0.45, heave = 2 }
    if not self.g then
        self.g = { hz = tgt.hz, amp = tgt.amp, lift = tgt.lift, down = tgt.down, heave = tgt.heave }
    else
        local k = min(1, dt * (self.gait == "dash" and 12 or 5))   -- 冲刺收翅要快，其他 ~0.2 秒过渡
        for key, v in pairs(tgt) do
            local cur = self.g[key] or v
            self.g[key] = cur + (v - cur) * k
        end
    end
    return self.g
end
Follow.GAIT_ORDER = GAIT_ORDER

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
    local cb = self.combatBlend
    if cb > 0 then
        up = up + (c.CombatExtraHeight or 65) * cb
        back = back + (c.CombatExtraBack or -60) * cb
        side = side + (side >= 0 and 1 or -1) * (c.CombatExtraSide or 60) * cb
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

    -- 别挡画面中间：从镜头看过去，精灵离正前方的水平夹角太小，就沿镜头右方向推开
    local cam = input.camLoc
    local minDeg = c.AvoidCenterDeg or 0
    if cam and minDeg > 0 then
        local dx, dy = ax - cam.X, ay - cam.Y
        local f = dx * fx + dy * fy           -- 镜头前方的距离
        local l = dx * rx + dy * ry           -- 横向偏移（右为正）
        if f > 1 then
            local need = math.tan(rad(minDeg)) * f
            if abs(l) < need then
                local sgn = (l ~= 0 and (l > 0 and 1 or -1)) or (side >= 0 and 1 or -1)
                if side ~= 0 then sgn = side > 0 and 1 or -1 end
                local push = sgn * need - l
                ax, ay = ax + rx * push, ay + ry * push
            end
        end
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

    self.combatBlend = self.combatBlend + ((input.combat and 1 or 0) - self.combatBlend) * min(1, dt * 3)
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
    local gp = self:updateGait(dt, speed)
    -- 帧率低时限制频率：一拍至少 MinFramesPerFlap 帧，否则被采样成几个点，看起来像掉帧
    if dt > 1e-4 then self.fps = self.fps + (1 / dt - self.fps) * min(1, dt * 2) end
    -- 波形最陡处每秒转 pi*amp*hz/down 度；限制它除以帧率不超过 MaxWingStepDeg
    local amp = gp.amp + self.excite * 6
    local hzCap = max(2.0, (c.MaxWingStepDeg or 30) * self.fps * gp.down / (pi * max(amp, 1)))
    local hz = min(gp.hz + self.excite * 2.0, hzCap)
    self.flapPhase = (self.flapPhase + dt * hz) % 1
    local shape = Follow.flapShape(self.flapPhase, gp.down)   -- +1 翅膀最高，-1 最低
    local wing = shape * amp + gp.lift
    local heave = -shape * gp.heave                            -- 下拍时身体被托起

    -- 呼吸式缩放 + 说话时的“嘴巴”节奏（身体轻微挤压）
    local breathe = 1 + sin(self.t * 2 * pi * 0.35) * 0.025
    local talkSquash = input.talking and (math.abs(sin(self.t * 13)) * 0.06) or 0
    local s = 1 -- 整体大小由 Actor 缩放（config.Scale）负责，这里只做相对的呼吸/挤压
    local scale = { X = s * breathe * (1 + talkSquash * 0.5), Y = s * breathe * (1 + talkSquash * 0.5), Z = s * breathe * (1 - talkSquash) }

    local glow = clamp(0.65 + 0.35 * sin(self.t * 2 * pi * 0.5) * 0.5 + self.excite * 0.35, 0, 1.5)
    glow = glow * lerp(1, c.CombatLightScale or 1, self.combatBlend)

    return {
        pos = { X = p.X, Y = p.Y, Z = p.Z + bob + hopZ + heave },
        target = target,
        yaw = self.yaw, pitch = self.pitch, roll = self.roll,
        wing = wing, scale = scale, glow = glow,
        teleported = self.teleported, speed = myspeed, idle = self.idleBlend, gait = self.gait,
        combat = self.combatBlend,
        sizeScale = lerp(1, c.CombatScale or 1, self.combatBlend),
        lightScale = lerp(1, c.CombatLightScale or 1, self.combatBlend),
    }
end

return Follow
