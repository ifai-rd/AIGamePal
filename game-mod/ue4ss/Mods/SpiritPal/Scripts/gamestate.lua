-- 读取游戏状态并识别“值得吐槽”的事件。全部只读，不修改游戏数据。
-- 事件：map_changed / player_died / player_respawned / big_hit / low_hp / recovered /
--       boss_appeared / boss_gone / combat_start / combat_end / idle_long /
--       critical_hp（血快空了）/ healed（回血，多半是喝药）/ fell（从高处掉下去）/
--       wandering（走了很远却在原地打转，多半迷路）/ stamina_out（体力耗尽，要游戏里有体力属性）
local U = require("util")

local GS = {}
GS.__index = GS

function GS.new(cfg, emit)
    return setmetatable({
        cfg = cfg, emit = emit,
        map = nil, hp = nil, hpMax = nil, dead = false, lowWarned = false,
        lastHitAt = -1e9, combat = false, boss = nil, bossHp = nil, bossHpMax = nil,
        idleSince = os.clock(), idleFired = false, lastPos = nil,
        deaths = 0, bossesSeen = {}, sessionStart = os.time(),
        nextBossScan = 0, lastSnapshot = {},
        critWarned = false, respawnAt = -1e9, trail = {}, nextTrail = 0, lastWander = -1e9,
        zHist = {}, fellAt = -1e9, attrs = nil, staminaOut = false,
    }, GS)
end

local function readHealth(pawn)
    local hp, mx
    pcall(function()
        local a = pawn.AttributeSetBase
        if U.valid(a) then
            hp = U.num(a.Health.CurrentValue)
            local okm, m = pcall(function() return a.MaxHealth.CurrentValue end)
            if okm then mx = U.num(m) end
        end
    end)
    return hp, mx
end
GS.readHealth = readHealth

-- 第一次进游戏时把玩家属性集里的所有属性名列出来（写进日志，方便以后接更多数据），
-- 并找出像“体力/耐力/精力”的那一个。游戏没有就什么都不做。
local STAMINA_PAT = { "stamina", "endurance", "energy", "vigor", "tili", "sp$" }
local function discoverAttrs(pawn)
    local names = {}
    pcall(function()
        local a = pawn.AttributeSetBase
        if not U.valid(a) then return end
        a:GetClass():ForEachProperty(function(prop)
            local n = prop:GetFName():ToString()
            local ok = pcall(function() return a[n].CurrentValue end)
            if ok then names[#names + 1] = n end
        end)
    end)
    local found = { names = names }
    for _, n in ipairs(names) do
        local low = n:lower()
        if not low:find("^max") then
            for _, p in ipairs(STAMINA_PAT) do
                if low:find(p) then
                    found.stamina = found.stamina or n
                end
            end
        end
    end
    if found.stamina then
        for _, n in ipairs(names) do
            if n:lower() == ("max" .. found.stamina):lower() then found.staminaMax = n end
        end
    end
    return found
end
GS.discoverAttrs = discoverAttrs

local function attr(pawn, name)
    if not name then return nil end
    local v
    pcall(function() v = U.num(pawn.AttributeSetBase[name].CurrentValue) end)
    return v
end

local function prettyName(actor)
    local name
    pcall(function()
        local s = U.find("/Script/Engine.Default__KismetSystemLibrary")
        if s then name = s:GetDisplayName(actor) end
    end)
    if type(name) ~= "string" or name == "" then
        pcall(function() name = actor:GetFName():ToString() end)
    end
    name = tostring(name or "?")
    name = name:gsub("^BP_", ""):gsub("_C_%d+$", ""):gsub("_C$", ""):gsub("_%d+$", "")
    return name
end

-- 找当前显示中的 Boss 血条（游戏自己的 WB_BossHPBar），读出 Boss 名字和血量
function GS:_scanBoss()
    local found
    local ok, list = pcall(FindAllOf, "WB_BossHPBar_C")
    if ok and list then
        for _, w in ipairs(list) do
            pcall(function()
                if found or not U.valid(w) then return end
                if w:IsInViewport() ~= true then return end
                local vis = w:GetVisibility()
                if vis == 1 or vis == 2 then return end   -- Collapsed / Hidden
                local ch = w.Character
                if not U.valid(ch) then return end
                local hp, mx = readHealth(ch)
                found = { actor = ch, name = prettyName(ch), hp = hp, max = mx, key = U.addr(ch) }
            end)
        end
    end
    return found
end

-- 掉落 & 迷路：只看玩家坐标
function GS:_movement(now, pos, combat)
    local cfg = self.cfg
    -- 掉落：3 秒内高度掉了 FallHeight 以上
    local zh = self.zHist
    zh[#zh + 1] = { t = now, z = pos.Z }
    while #zh > 1 and now - zh[1].t > 3 do table.remove(zh, 1) end
    local top = pos.Z
    for _, h in ipairs(zh) do if h.z > top then top = h.z end end
    if top - pos.Z >= (cfg.FallHeight or 1200) and now - self.fellAt > 6 and not self.dead then
        self.fellAt = now
        self.zHist = { { t = now, z = pos.Z } }
        self.emit("fell", { meters = math.floor((top - pos.Z) / 100) })
    end
    -- 迷路：最近 WanderSeconds 秒里走了很长的路，离起点却没多远（不算打架和站着发呆）
    if now >= self.nextTrail then
        self.nextTrail = now + 2
        local tr = self.trail
        if combat then
            self.trail = {}
            return
        end
        tr[#tr + 1] = { t = now, x = pos.X, y = pos.Y }
        local win = cfg.WanderSeconds or 120
        while #tr > 1 and now - tr[1].t > win do table.remove(tr, 1) end
        if #tr >= 10 and now - tr[1].t >= win * 0.9 and now - self.lastWander > (cfg.WanderCooldown or 420) then
            local path = 0
            for i = 2, #tr do
                path = path + math.sqrt((tr[i].x - tr[i - 1].x) ^ 2 + (tr[i].y - tr[i - 1].y) ^ 2)
            end
            local net = math.sqrt((tr[#tr].x - tr[1].x) ^ 2 + (tr[#tr].y - tr[1].y) ^ 2)
            if path >= (cfg.WanderPath or 4000) and net <= path * 0.2 then
                self.lastWander = now
                self.trail = {}
                self.emit("wandering", { meters = math.floor(path / 100), net = math.floor(net / 100),
                    seconds = math.floor(win) })
            end
        end
    end
end

function GS:update(ctx)
    local now = os.clock()
    local pawn, world = ctx.pawn, ctx.world
    local cfg = self.cfg

    -- 地图
    local map
    pcall(function() map = ctx.statics:GetCurrentLevelName(world, true) end)
    if type(map) ~= "string" then map = U.str(map) end
    if map and map ~= self.map then
        local old = self.map
        self.map = map
        if old then self.emit("map_changed", { map = map, from = old }) end
        self.boss = nil
    end

    -- 先看移动（掉落要在判死亡之前算，才知道是不是摔死的）
    local pos = U.vec(pawn:K2_GetActorLocation())
    if pos then self:_movement(now, pos, self.combat) end

    -- 血量 / 死亡
    local hp, mx = readHealth(pawn)
    if hp then
        local maxv = mx or self.hpMax or hp
        if mx then self.hpMax = mx end
        if self.hp then
            local drop = self.hp - hp
            if drop > 0 then
                self.lastHitAt = now
                if maxv > 0 and drop / maxv >= cfg.BigHitRatio and hp > 0 then
                    self.emit("big_hit", { lost = math.floor(drop), hp = math.floor(hp), max = math.floor(maxv) })
                end
            end
            if hp <= 0 and not self.dead then
                self.dead = true
                self.deaths = self.deaths + 1
                self.emit("player_died", { deaths = self.deaths, boss = self.boss and self.boss.name or nil,
                    fell = (now - self.fellAt < 4) or nil,
                    bossHpRatio = (self.boss and self.boss.hp and self.boss.max and self.boss.max > 0) and (self.boss.hp / self.boss.max) or nil })
            elseif hp > 0 and self.dead then
                self.dead = false
                self.lowWarned = false
                self.critWarned = false
                self.respawnAt = now
                self.emit("player_respawned", { deaths = self.deaths })
            elseif drop < 0 and not self.dead and maxv > 0 and now - self.respawnAt > 3
                and -drop / maxv >= (cfg.HealRatio or 0.15) then
                -- 突然回了一大截血：多半是喝药/用了回血道具
                self.emit("healed", { from = math.floor(100 * self.hp / maxv), to = math.floor(100 * hp / maxv),
                    wasted = self.hp / maxv >= 0.8, combat = self.combat, boss = self.boss and self.boss.name or nil })
            end
            if maxv > 0 and hp > 0 then
                local r = hp / maxv
                if r <= (cfg.CriticalHpRatio or 0.1) and not self.critWarned then
                    self.critWarned = true
                    self.lowWarned = true
                    self.emit("critical_hp", { ratio = r, percent = math.floor(100 * r), combat = self.combat,
                        boss = self.boss and self.boss.name or nil })
                elseif r <= cfg.LowHpRatio and not self.lowWarned then
                    self.lowWarned = true
                    self.emit("low_hp", { ratio = r, percent = math.floor(100 * r), combat = self.combat,
                        boss = self.boss and self.boss.name or nil })
                elseif r >= 0.9 and self.lowWarned then
                    self.lowWarned = false
                    self.critWarned = false
                    self.emit("recovered", { ratio = r })
                end
            end
        end
        self.hp = hp
    end

    -- Boss（每 0.5 秒扫一次）
    if now >= self.nextBossScan then
        self.nextBossScan = now + 0.5
        local b = self:_scanBoss()
        if b and (not self.boss or self.boss.key ~= b.key) then
            local first = not self.bossesSeen[b.name]
            self.bossesSeen[b.name] = (self.bossesSeen[b.name] or 0) + 1
            self.emit("boss_appeared", { boss = b.name, firstTime = first, hp = b.hp, max = b.max })
        elseif not b and self.boss then
            local last = self.boss
            local beaten = (last.hp ~= nil and last.hp <= 0) or (not self.dead and last.max and last.hp and last.hp / last.max < 0.08)
            self.emit("boss_gone", { boss = last.name, likelyDefeated = beaten and true or false, playerDead = self.dead })
        end
        if b then
            self.boss = b
        else
            self.boss = nil
        end
    elseif self.boss and U.valid(self.boss.actor) then
        local h, m = readHealth(self.boss.actor)
        if h then self.boss.hp = h end
        if m then self.boss.max = m end
    end

    -- 战斗状态：最近 8 秒挨过打，或者 Boss 血条在显示
    local combat = (now - self.lastHitAt < 8) or self.boss ~= nil
    if combat ~= self.combat then
        self.combat = combat
        self.emit(combat and "combat_start" or "combat_end", { boss = self.boss and self.boss.name or nil })
    end

    -- 发呆
    if pos and self.lastPos then
        local d = math.abs(pos.X - self.lastPos.X) + math.abs(pos.Y - self.lastPos.Y) + math.abs(pos.Z - self.lastPos.Z)
        if d > 30 or combat then
            self.idleSince = now
            self.idleFired = false
            self.lastPos = pos
        end
    elseif pos then
        self.lastPos = pos
    end

    -- 体力（游戏有这个属性才生效）
    if not self.attrs then
        self.attrs = discoverAttrs(pawn)
        U.log("玩家属性：" .. table.concat(self.attrs.names, ",") .. " 体力=" .. tostring(self.attrs.stamina))
    end
    local st = attr(pawn, self.attrs.stamina)
    if st then
        local stMax = attr(pawn, self.attrs.staminaMax) or self.stMaxSeen or st
        self.stMaxSeen = math.max(self.stMaxSeen or 0, stMax, st)
        local r = self.stMaxSeen > 0 and st / self.stMaxSeen or 1
        if r <= 0.05 and not self.staminaOut then
            self.staminaOut = true
            self.emit("stamina_out", { combat = combat, boss = self.boss and self.boss.name or nil })
        elseif r >= 0.5 then
            self.staminaOut = false
        end
    end

    if not self.idleFired and now - self.idleSince > cfg.IdleChatSeconds then
        self.idleFired = true
        self.emit("idle_long", { seconds = math.floor(now - self.idleSince) })
    end

    return {
        map = self.map, hp = self.hp, hpMax = self.hpMax, dead = self.dead, combat = self.combat,
        boss = self.boss and self.boss.name or nil,
        bossHp = self.boss and self.boss.hp or nil, bossHpMax = self.boss and self.boss.max or nil,
        deaths = self.deaths, pos = pos,
        idleSeconds = math.floor(now - self.idleSince),
        sessionMinutes = math.floor((os.time() - self.sessionStart) / 60),
    }
end

return GS
