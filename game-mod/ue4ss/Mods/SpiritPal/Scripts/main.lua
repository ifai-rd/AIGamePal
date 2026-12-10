-- SpiritPal（灵伴）· 影之刃零 AI 飞行陪伴宠物 —— 游戏内部分（UE4SS Lua）
-- 负责：生成并驱动小精灵跟随飞行、头顶气泡字幕、导出游戏状态/事件给桌面陪伴程序、执行程序发来的指令。
-- 所有引擎调用都在游戏线程里进行；任何一步出错只关闭对应功能，不影响游戏。
local VERSION = "1.4.0"

-- 定位本 mod 目录（.../ue4ss/Mods/SpiritPal）
local function modDir()
    local src = debug.getinfo(1, "S").source or ""
    src = src:gsub("^@", ""):gsub("\\", "/")
    local dir = src:match("^(.*)/Scripts/[^/]+$")
    return dir or "ue4ss/Mods/SpiritPal"
end
local MOD_DIR = modDir()
local RUNTIME = MOD_DIR .. "/runtime"

local U = require("util")
U.setLogFile(RUNTIME .. "/spiritpal.log")
do local f = io.open(RUNTIME .. "/spiritpal.log", "wb"); if f then f:close() end end

local cfg = require("config")
local Follow = require("follow")
local Body = require("body")
local Bubble = require("bubble")
local Bridge = require("bridge")
local GameState = require("gamestate")
local UEHelpers = require("UEHelpers")

U.log("v" .. VERSION .. " 加载中，目录=" .. MOD_DIR)

local S = {
    enabled = cfg.Enabled ~= false,
    userHidden = false,
    follow = Follow.new(cfg),
    body = Body.new(cfg),
    bubble = Bubble.new(cfg),
    bridge = cfg.BridgeEnabled and Bridge.new(RUNTIME) or nil,
    gs = nil,
    worldKey = nil,
    lastClock = nil,
    talkingUntil = 0,
    talking = false,
    emoteExcite = 0, emoteUntil = 0,
    nextState = 0, nextInbox = 0, nextGS = 0,
    spawnRetryAt = 0, spawnFails = 0,
    faults = 0,
    snapshot = {},
    lastHiddenReason = nil,
    normalView = {},      -- 正常游戏时的视角目标类型
    playerActive = false, -- 玩家这一帧是否在移动（说明不是过场）
    scaleSet = false,
}

local function emit(name, data)
    if S.bridge then S.bridge:event(name, data) end
    if cfg.Debug then U.log("事件 " .. name .. " " .. U.json(data or {})) end
end
S.gs = GameState.new(cfg, emit)

---------------------------------------------------------------- 上下文
local function context()
    local pc = UEHelpers.GetPlayerController()
    if not U.valid(pc) then return nil end
    local pawn = U.field(pc, "Pawn")
    if not U.valid(pawn) then return nil end
    local world = U.call(pawn, "GetWorld")
    if not U.valid(world) then return nil end
    local statics = U.find("/Script/Engine.Default__GameplayStatics")
    if not statics then return nil end
    return { pc = pc, pawn = pawn, world = world, statics = statics }
end

local function cameraYaw(ctx)
    local cam = U.field(ctx.pc, "PlayerCameraManager")
    if U.valid(cam) then
        local r = U.call(cam, "GetCameraRotation")
        if r and U.num(r.Yaw) then return r.Yaw, cam end
    end
    local r = U.call(ctx.pc, "GetControlRotation")
    return (r and U.num(r.Yaw)) or 0, cam
end

-- 是否应该隐藏，返回原因
local function hiddenReason(ctx, cam)
    if not S.enabled or S.userHidden then return "user" end
    if cfg.HideWhenPaused then
        local ok, paused = pcall(function() return ctx.statics:IsGamePaused(ctx.world) end)
        if ok and paused == true then return "paused" end
    end
    if cfg.HideInCutscene then
        if U.field(ctx.pc, "bCinematicMode") == true then return "cinematic" end
        if U.field(ctx.pawn, "bHidden") == true then return "player_hidden" end
        if U.valid(cam) then
            local ok, target = pcall(function() return cam:GetViewTarget() end)
            if ok and U.valid(target) and U.addr(target) ~= U.addr(ctx.pawn) then
                local cls = ""
                pcall(function() cls = target:GetClass():GetFName():ToString() end)
                if S.playerActive then
                    -- 玩家正在操作角色时看到的视角目标类型 = 正常游戏镜头
                    S.normalView[cls] = true
                elseif not S.normalView[cls] then
                    local owner = U.call(target, "GetOwner")
                    if U.addr(owner) ~= U.addr(ctx.pawn) and U.addr(owner) ~= U.addr(ctx.pc) then return "viewtarget" end
                end
            end
        end
    end
    if cfg.HideInCombat and S.gs.combat then return "combat" end
    return nil
end

---------------------------------------------------------------- 指令
local EMOTES = {
    happy = { excite = 0.8, hop = true, secs = 1.6 },
    excited = { excite = 1.0, hop = true, secs = 2.0 },
    surprised = { excite = 1.0, hop = true, secs = 1.0 },
    angry = { excite = 1.0, hop = false, secs = 2.0 },
    smug = { excite = 0.5, hop = true, secs = 1.5 },
    sad = { excite = 0.0, hop = false, secs = 2.5 },
    neutral = { excite = 0.0, hop = false, secs = 0.1 },
}

local function parseColor(s)
    local r, g, b = tostring(s or ""):match("^%s*([%d%.]+)%s*,%s*([%d%.]+)%s*,%s*([%d%.]+)")
    r, g, b = tonumber(r), tonumber(g), tonumber(b)
    if r and g and b then return { R = r, G = g, B = b } end
end

local function runCommand(c)
    local cmd = c[1]
    if cmd == "say" then
        S.bubble:say(c[2] or "", tonumber(c[3]))
    elseif cmd == "talk" then
        S.talking = c[2] == "1"
        S.talkingUntil = os.clock() + (tonumber(c[3]) or 30)
    elseif cmd == "emote" then
        local e = EMOTES[c[2] or ""]
        if e then
            S.emoteExcite = e.excite
            S.emoteUntil = os.clock() + e.secs
            if e.hop then S.follow:pulseHop() end
        end
    elseif cmd == "visible" then
        S.userHidden = c[2] == "0"
    elseif cmd == "mode" then
        S.follow:setMode(c[2])
    elseif cmd == "colors" then
        local cols = {}
        cols.body = parseColor(c[2]); cols.wing = parseColor(c[3]); cols.accent = parseColor(c[4])
        cols.hair = parseColor(c[5])
        S.body:setColors(cols)
        local light = parseColor(c[6])
        if light then S.body:setLightColor(light) end
    elseif cmd == "look" then
        -- look <整体缩放> <灯光亮度> <翅膀大小>（设置页面实时预览用）
        local scale, light, wings = tonumber(c[2]), tonumber(c[3]), tonumber(c[4])
        if scale and scale > 0.2 and scale < 4 then cfg.Scale = scale end
        if wings and wings > 0.2 and wings < 3 then S.body.wingScale = wings end
        if light and light >= 0 and light <= 5000 then
            local hadLight = (cfg.LightIntensity or 0) > 0
            cfg.LightIntensity = light
            if light > 0 and not hadLight and S.body:alive() then   -- 原来没生成灯光：重新生成一次
                S.body:destroy(); S.spawnRetryAt = 0
            end
        end
    elseif cmd == "mesh" then
        -- mesh <StaticMesh 路径或空> <缩放>：换成游戏里现成的模型，重新生成
        local path = c[2] or ""
        if path ~= cfg.BodyMeshOverride or tonumber(c[3]) ~= cfg.BodyOverrideScale then
            cfg.BodyMeshOverride = path
            cfg.BodyOverrideScale = tonumber(c[3]) or 1
            if S.body:alive() then S.body:destroy(); S.spawnRetryAt = 0 end
        end
    elseif cmd == "bubble" then
        cfg.ShowBubble = c[2] ~= "0"
        cfg.ShowNameTag = c[3] ~= "0"
    elseif cmd == "name" then
        cfg.NameTag = c[2] or cfg.NameTag
    elseif cmd == "clear" then
        S.bubble:clear()
    elseif cmd == "ping" then
        emit("pong", { version = VERSION })
    end
end

---------------------------------------------------------------- 每帧
local function frame()
    local now = os.clock()
    local dt = S.lastClock and (now - S.lastClock) or 0.016
    S.lastClock = now

    -- 指令（就算没进地图也要读，保证“清空”之类能及时生效）
    if S.bridge and now >= S.nextInbox then
        S.nextInbox = now + cfg.InboxIntervalMs / 1000
        for _, c in ipairs(S.bridge:poll()) do
            local ok, err = pcall(runCommand, c)
            if not ok then U.warn("cmd", err) end
        end
    end

    local ctx = context()
    if not ctx then
        S.bubble:hideAll()
        if S.bridge and now >= S.nextState then
            S.nextState = now + 1
            S.bridge:writeState({ inGame = false, t = os.time(), version = VERSION })
        end
        return
    end

    -- 换图：旧 Actor 已随旧世界销毁
    local wk = U.addr(ctx.world)
    if wk ~= S.worldKey then
        S.worldKey = wk
        S.body.actor = nil
        S.body.parts = {}
        S.scaleSet = false
        S.follow.pos = nil
        S.spawnRetryAt = now + 1.5   -- 等场景稳定一点再生成
    end

    -- 游戏状态与事件
    if now >= S.nextGS then
        S.nextGS = now + 0.25
        local ok, snap = pcall(function() return S.gs:update(ctx) end)
        if ok then S.snapshot = snap else U.warn("gamestate", snap) end
    end

    local yaw, cam = cameraYaw(ctx)
    local v0 = U.vec(U.call(ctx.pawn, "GetVelocity"))
    S.playerActive = v0 ~= nil and (v0.X * v0.X + v0.Y * v0.Y) > 2500 and U.field(ctx.pc, "bCinematicMode") ~= true
    local reason = hiddenReason(ctx, cam)

    -- 生成身体
    if not S.body:alive() and now >= S.spawnRetryAt then
        local ok, err = S.body:spawn(ctx.world, ctx.pawn)
        if ok then
            U.log("精灵已生成：" .. U.json(S.body.report))
            S.spawnFails = 0
            S.body.hidden = false
            S.scaleSet = false
        else
            S.spawnFails = S.spawnFails + 1
            S.spawnRetryAt = now + math.min(30, 2 * S.spawnFails)
            U.warn("spawn", err)
        end
    end

    local talkingNow = S.talking and now < S.talkingUntil
    local excite = now < S.emoteUntil and S.emoteExcite or 0
    local ploc = U.vec(U.call(ctx.pawn, "K2_GetActorLocation"))
    if not ploc then return end
    local pvel = U.vec(U.call(ctx.pawn, "GetVelocity")) or { X = 0, Y = 0, Z = 0 }
    if cfg.PredictFrame then
        -- 本回调在引擎 Tick 之前执行，拿到的是上一帧的位置；按速度补一帧，和镜头对齐
        local k = math.min(dt, 0.05)
        ploc = { X = ploc.X + pvel.X * k, Y = ploc.Y + pvel.Y * k, Z = ploc.Z + pvel.Z * k }
    end

    local camLoc = U.valid(cam) and U.vec(U.call(cam, "GetCameraLocation")) or nil
    local out = S.follow:step(dt, {
        player = ploc, playerVel = pvel, camYaw = yaw, camLoc = camLoc,
        combat = S.gs.combat, talking = talkingNow, emoteExcite = excite,
    })

    if S.body:alive() then
        if reason == nil and camLoc and (cfg.HideCloserThan or 0) > 0 then
            local dx, dy, dz = out.pos.X - camLoc.X, out.pos.Y - camLoc.Y, out.pos.Z - camLoc.Z
            if dx * dx + dy * dy + dz * dz < cfg.HideCloserThan * cfg.HideCloserThan then reason = "too_close" end
        end
        S.body:setHidden(reason ~= nil)
        if reason == nil then
            local want = cfg.Scale * (out.sizeScale or 1)
            local scale = nil
            if not S.scaleSet or math.abs(want - (S.lastScale or 0)) > 0.005 then scale = want; S.lastScale = want end
            S.body:place(out.pos, out.yaw, out.pitch, out.roll, scale, out.teleported)
            S.scaleSet = true
            S.body:applyTransforms(out.wing, out.scale, out.glow)
            if out.teleported then S.follow:pulseHop() end
        end
    end
    if reason ~= S.lastHiddenReason then
        S.lastHiddenReason = reason
        if cfg.Debug then U.log("隐藏原因: " .. tostring(reason)) end
    end

    S.bubble:update(ctx.pc, ctx.world, { X = out.pos.X, Y = out.pos.Y, Z = out.pos.Z + 32 * cfg.Scale }, reason ~= nil)

    if S.bridge and now >= S.nextState then
        S.nextState = now + cfg.StateIntervalMs / 1000
        local s = S.snapshot or {}
        S.bridge:writeState({
            inGame = true, version = VERSION, t = os.time(),
            map = s.map, hp = s.hp, hpMax = s.hpMax, dead = s.dead, combat = s.combat,
            boss = s.boss, bossHp = s.bossHp, bossHpMax = s.bossHpMax,
            deaths = s.deaths, idleSeconds = s.idleSeconds, sessionMinutes = s.sessionMinutes,
            petVisible = reason == nil, hiddenReason = reason, mode = S.follow.mode, gait = S.follow.gait,
            speed = math.floor(math.sqrt(pvel.X * pvel.X + pvel.Y * pvel.Y)),
        })
    end
end

local function guarded()
    local ok, err = pcall(frame)
    if not ok then
        S.faults = S.faults + 1
        U.warn("frame", err)
        if S.faults > 200 then
            S.enabled = false
            U.log("错误过多，精灵已自动关闭。请把 runtime/spiritpal.log 发给作者。")
        end
    end
end

---------------------------------------------------------------- 循环
if cfg.UpdateEveryFrame ~= false and EngineTickAvailable and type(LoopInGameThreadAfterFrames) == "function" then
    U.log("刷新方式：每帧（EngineTick）")
    LoopInGameThreadAfterFrames(1, guarded)
elseif type(LoopInGameThreadWithDelay) == "function" then
    U.log("刷新方式：定时 " .. tostring(cfg.UpdateMs) .. "ms")
    LoopInGameThreadWithDelay(cfg.UpdateMs, guarded)
else
    local pending = false
    LoopAsync(cfg.UpdateMs, function()
        if not pending then
            pending = true
            ExecuteInGameThread(function() guarded(); pending = false end)
        end
        return false
    end)
end

if type(RegisterLoadMapPostHook) == "function" then
    RegisterLoadMapPostHook(function()
        S.worldKey = nil
    end)
end

---------------------------------------------------------------- 快捷键
local function key(name) return Key[name] or Key.F10 end
local function inGame(fn) ExecuteInGameThread(function() local ok, e = pcall(fn); if not ok then U.warn("key", e) end end) end

-- 攻击键：按下就算进入战斗（不消耗按键，游戏照常收到）
for _, name in ipairs(cfg.AttackKeys or {}) do
    if Key[name] then
        pcall(RegisterKeyBind, Key[name], function() S.gs.lastAttackAt = os.clock() end)
    end
end

RegisterKeyBind(key(cfg.KeyToggle), function()
    inGame(function()
        S.userHidden = not S.userHidden
        U.log(S.userHidden and "精灵：隐藏" or "精灵：显示")
        emit("pet_toggled", { visible = not S.userHidden })
    end)
end)
RegisterKeyBind(key(cfg.KeyCycleMode), { ModifierKey.CONTROL }, function()
    inGame(function()
        local m = S.follow:cycleMode()
        local names = { shoulder_right = "右肩", shoulder_left = "左肩", above = "头顶" }
        S.bubble:say("我换到" .. (names[m] or m) .. "啦～", 2)
        U.log("位置模式: " .. m)
    end)
end)
RegisterKeyBind(key(cfg.KeyDiagnostics), { ModifierKey.CONTROL, ModifierKey.SHIFT }, function()
    inGame(function()
        local ctx = context()
        U.log("诊断 enabled=" .. tostring(S.enabled) .. " faults=" .. S.faults .. " body=" .. U.json(S.body.report)
            .. " alive=" .. tostring(S.body:alive()) .. " hidden=" .. tostring(S.lastHiddenReason))
        U.log("诊断 state=" .. U.json(S.snapshot or {}))
        if ctx then
            U.log("诊断 pawn=" .. tostring(ctx.pawn:GetFullName()))
            local hp, mx = GameState.readHealth(ctx.pawn)
            U.log("诊断 hp=" .. tostring(hp) .. "/" .. tostring(mx))
        end
        S.bubble:say("诊断信息写好啦，在 runtime/spiritpal.log 里～", 3)
    end)
end)

U.log("v" .. VERSION .. " 已加载。F10 显示/隐藏 · Ctrl+F10 换位置 · Ctrl+Shift+F10 诊断")
