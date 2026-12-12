-- 精灵的“身体”：在世界里生成一个无碰撞的 Actor，用引擎基础形状拼出原创小精灵造型，
-- 并挂点光源（和可选的 Niagara 拖尾）。所有调用都包在 pcall 里，单个部件失败不影响其它部件。
-- 只能在游戏线程调用。
local U = require("util")

local Body = {}
Body.__index = Body

local MESH = {
    sphere = { "/Engine/BasicShapes/Sphere.Sphere", "/Engine/EngineMeshes/Sphere.Sphere" },
    cone = { "/Engine/BasicShapes/Cone.Cone" },
    cylinder = { "/Engine/BasicShapes/Cylinder.Cylinder" },
    cube = { "/Engine/BasicShapes/Cube.Cube" },
}
local MATERIALS = {
    "/Engine/BasicShapes/BasicShapeMaterial.BasicShapeMaterial",
    "/Engine/EngineMaterials/DefaultMaterial.DefaultMaterial",
}
local COLOR_PARAMS = { "Color", "BaseColor", "Base Color", "Tint", "EmissiveColor" }

local function quatFromYaw(yawDeg)
    local h = math.rad(yawDeg) / 2
    return { X = 0, Y = 0, Z = math.sin(h), W = math.cos(h) }
end

local function firstMesh(kind)
    for _, p in ipairs(MESH[kind] or {}) do
        local m = U.load(p)
        if m then return m, p end
    end
    return nil
end

local function firstMaterial()
    for _, p in ipairs(MATERIALS) do
        local m = U.load(p)
        if m then return m, p end
    end
    return nil
end

-- 造型定义（相对 Actor 原点，单位 cm；基础形状直径 100cm，scale 0.1 = 10cm）
-- 面朝 +X。颜色键：body / wing / accent / dark / white
local PARTS = {
    { name = "head",   mesh = "sphere",   loc = { 0, 0, 6 },     rot = { 0, 0, 0 },   scale = { 0.17, 0.17, 0.165 }, color = "body" },
    { name = "hair",   mesh = "sphere",   loc = { -1.6, 0, 9.6 }, rot = { 0, 0, 0 },  scale = { 0.18, 0.185, 0.15 }, color = "hair" },
    { name = "pin",    mesh = "sphere",   loc = { 2, 7.6, 13 },  rot = { 0, 0, 0 },   scale = { 0.05, 0.05, 0.06 },  color = "accent", lamp = true },
    { name = "dress",  mesh = "cone",     loc = { 0, 0, -9 },    rot = { 0, 0, 0 },   scale = { 0.15, 0.15, 0.17 },  color = "accent" },
    { name = "lamp",   mesh = "sphere",   loc = { 0, 0, -19 },   rot = { 0, 0, 0 },   scale = { 0.075, 0.075, 0.075 }, color = "white", lamp = true },
    { name = "eyeL",   mesh = "sphere",   loc = { 7.4, -2.9, 7.5 }, rot = { 0, 0, 0 }, scale = { 0.022, 0.03, 0.04 }, color = "dark" },
    { name = "eyeR",   mesh = "sphere",   loc = { 7.4, 2.9, 7.5 },  rot = { 0, 0, 0 }, scale = { 0.022, 0.03, 0.04 }, color = "dark" },
    { name = "blushL", mesh = "sphere",   loc = { 6.6, -4.9, 4.6 }, rot = { 0, 0, 0 }, scale = { 0.012, 0.03, 0.016 }, color = "accent" },
    { name = "blushR", mesh = "sphere",   loc = { 6.6, 4.9, 4.6 },  rot = { 0, 0, 0 }, scale = { 0.012, 0.03, 0.016 }, color = "accent" },
    { name = "antL",   mesh = "cylinder", loc = { -1, -3.5, 19 },  rot = { 0, 0, -22 }, scale = { 0.008, 0.008, 0.09 }, color = "dark" },
    { name = "antR",   mesh = "cylinder", loc = { -1, 3.5, 19 },   rot = { 0, 0, 22 },  scale = { 0.008, 0.008, 0.09 }, color = "dark" },
    { name = "tipL",   mesh = "sphere",   loc = { -1, -5.3, 23.4 }, rot = { 0, 0, 0 }, scale = { 0.03, 0.03, 0.03 }, color = "wing" },
    { name = "tipR",   mesh = "sphere",   loc = { -1, 5.3, 23.4 },  rot = { 0, 0, 0 }, scale = { 0.03, 0.03, 0.03 }, color = "wing" },
    -- 翅膀：扁平椭球，挂在背后，roll 方向扇动（UE 的 Roll 正值让 +Y 一侧向下：上翅外端朝上呈 V 形，下翅外端朝下）
    { name = "wingUL", mesh = "sphere",   loc = { -7, -10, 4 },  rot = { 0, 0, 30 }, scale = { 0.012, 0.17, 0.11 }, color = "wing", wing = -1, upper = true },
    { name = "wingUR", mesh = "sphere",   loc = { -7, 10, 4 },   rot = { 0, 0, -30 },  scale = { 0.012, 0.17, 0.11 }, color = "wing", wing = 1, upper = true },
    { name = "wingLL", mesh = "sphere",   loc = { -6, -7.5, -6 }, rot = { 0, 0, -25 }, scale = { 0.01, 0.11, 0.07 }, color = "wing", wing = -1 },
    { name = "wingLR", mesh = "sphere",   loc = { -6, 7.5, -6 },  rot = { 0, 0, 25 }, scale = { 0.01, 0.11, 0.07 }, color = "wing", wing = 1 },
}
Body.PARTS = PARTS

function Body.new(cfg, skin)
    local self = setmetatable({ cfg = cfg, actor = nil, parts = {}, light = nil, trail = nil, hidden = false, skin = skin,
        colors = {
            body = cfg.BodyColor, wing = cfg.WingColor, accent = cfg.AccentColor,
            dark = { R = 0.03, G = 0.03, B = 0.05 }, white = { R = 1, G = 0.97, B = 0.8 },
            hair = cfg.HairColor or { R = 0.10, G = 0.16, B = 0.26 },
        }, report = {}, userColors = {} }, Body)
    self.baseColors = {}
    for k, c in pairs(self.colors) do self.baseColors[k] = c end
    self:_skinColors()
    return self
end

-- 阿萤用玩家的配色；其它形象用形象文件自带的颜色（配色只对阿萤生效，免得把纸鹤染成肉色）
function Body:_skinColors()
    local cols = {}
    for k, c in pairs(self.baseColors) do cols[k] = c end
    if self.skin and self.skin.colors then
        for k, c in pairs(self.skin.colors) do cols[k] = c end
    else
        for k, c in pairs(self.userColors) do cols[k] = c end
    end
    self.colors = cols
end

-- 换形象：销毁当前身体，下一帧按新形象重新生成
function Body:setSkin(skin)
    self:destroy()
    self.skin = skin
    self.report = {}
    self:_skinColors()
end

function Body:partDefs()
    return (self.skin and self.skin.parts) or PARTS
end

function Body:alive()
    return U.valid(self.actor)
end

local function rel(loc, rot, scale)
    return {
        Translation = { X = loc[1], Y = loc[2], Z = loc[3] },
        Rotation = { X = 0, Y = 0, Z = 0, W = 1 },
        Scale3D = { X = scale and scale[1] or 1, Y = scale and scale[2] or 1, Z = scale and scale[3] or 1 },
    }
end

function Body:_addComponent(classPath)
    local cls = U.find(classPath)
    if not cls then return nil, "class missing " .. classPath end
    local comp, err = U.call(self.actor, "AddComponentByClass", cls, false, rel({ 0, 0, 0 }), false)
    if not U.valid(comp) then return nil, "AddComponentByClass failed: " .. tostring(err) end
    return comp
end

function Body:_paint(comp, color, material)
    if not material or not color then return end
    local mid = U.call(comp, "CreateDynamicMaterialInstance", 0, material, FName("None"))
    if not U.valid(mid) then
        U.ok(comp, "SetMaterial", 0, material)
        return
    end
    local lc = { R = color.R, G = color.G, B = color.B, A = 1 }
    for _, p in ipairs(COLOR_PARAMS) do
        U.ok(mid, "SetVectorParameterValue", FName(p), lc)
    end
end

function Body:spawn(world, player)
    if self:alive() then return true end
    local statics = U.find("/Script/Engine.Default__GameplayStatics")
    local cls = U.find("/Script/Engine.StaticMeshActor")
    if not (statics and cls and U.valid(world)) then return false, "GameplayStatics/StaticMeshActor 不可用" end
    local loc = U.vec(player and player:K2_GetActorLocation()) or { X = 0, Y = 0, Z = 0 }
    loc.Z = loc.Z + 120
    local t = { Translation = loc, Rotation = quatFromYaw(0), Scale3D = { X = 1, Y = 1, Z = 1 } }
    -- 1 = AlwaysSpawn（忽略碰撞），1 = ScaleMethod 默认
    local actor, err = U.call(statics, "BeginDeferredActorSpawnFromClass", world, cls, t, 1, nil, 1)
    if not U.valid(actor) then return false, "生成失败: " .. tostring(err) end
    self.actor = actor
    self.world = world
    U.ok(actor, "SetMobility", 2)              -- Movable，必须在完成生成前设置
    U.call(statics, "FinishSpawningActor", actor, t, 1)
    U.ok(actor, "SetActorEnableCollision", false)
    U.ok(actor, "SetActorTickEnabled", false)
    local root = U.field(actor, "StaticMeshComponent")
    if U.valid(root) then
        U.ok(root, "SetMobility", 2)
        U.ok(root, "SetCollisionEnabled", 0)
        U.ok(root, "SetCastShadow", false)
    end
    self:_build()
    return true
end

function Body:_build()
    self.lightScale = nil
    local material = firstMaterial()
    self.report.material = material and "ok" or "missing"
    local override = self.cfg.BodyMeshOverride
    if type(override) == "string" and override ~= "" then
        local mesh = U.load(override)
        local comp = mesh and self:_addComponent("/Script/Engine.StaticMeshComponent")
        if comp and U.call(comp, "SetStaticMesh", mesh) ~= false then
            U.ok(comp, "SetCollisionEnabled", 0)
            local s = self.cfg.BodyOverrideScale or 1
            U.ok(comp, "SetRelativeScale3D", { X = s, Y = s, Z = s })
            self.parts[#self.parts + 1] = { def = { name = "override", loc = { 0, 0, 0 }, rot = { 0, 0, 0 }, scale = { s, s, s } }, comp = comp }
            self.report.override = "ok"
        else
            self.report.override = "加载失败: " .. override
            U.log("BodyMeshOverride 加载失败，改用默认外观: " .. override)
        end
    end
    if self.report.override ~= "ok" and self.skin and self.skin.hd and self.cfg.HDModel ~= false then
        local okh, comp, note, textured = pcall(function() return require("hdmesh").build(self, self.skin, self.world, self.cfg) end)
        if okh and comp then
            self.parts[#self.parts + 1] = { def = { name = "hd", loc = { 0, 0, 0 }, rot = { 0, 0, 0 }, scale = { 1, 1, 1 } }, comp = comp, hd = true }
            self.report.hd = "ok"
            self.lightScale = self.cfg.HDLightScale or 0.4   -- 高清模型离自带的点光太近容易照白，调弱
            self.report.skin = self.skin.id
            U.log("高清模型 " .. tostring(self.skin.id) .. "：" .. tostring(note))
        else
            self.report.hd = tostring(okh and note or comp)
            U.log("高清模型 " .. tostring(self.skin.id) .. " 画不出来，改用小方块：" .. self.report.hd)
        end
    end
    if self.report.override ~= "ok" and self.report.hd ~= "ok" then
        local okParts, failed = 0, {}
        local defs = self:partDefs()
        if self.skin and #defs == 0 and not self.skin.voxel then defs = PARTS end   -- 只有高清版却画不出来：用阿萤顶上
        for _, def in ipairs(defs) do
            local mesh = firstMesh(def.mesh)
            local comp = mesh and self:_addComponent("/Script/Engine.StaticMeshComponent")
            if comp then
                U.ok(comp, "SetMobility", 2)
                U.call(comp, "SetStaticMesh", mesh)
                U.ok(comp, "SetCollisionEnabled", 0)
                U.ok(comp, "SetCastShadow", false)
                U.ok(comp, "SetGenerateOverlapEvents", false)
                self:_paint(comp, self.colors[def.color], material)
                self.parts[#self.parts + 1] = { def = def, comp = comp }
                okParts = okParts + 1
            else
                failed[#failed + 1] = def.name
            end
        end
        self.report.parts = okParts .. "/" .. #defs
        if #failed > 0 then U.log("部分部件生成失败: " .. table.concat(failed, ",")) end
        if self.skin and self.skin.voxel then self:_buildVoxels(material) end
        self.report.skin = self.skin and self.skin.id or "ayin"
    end

    if (self.cfg.LightIntensity or 0) > 0 then
        local light = self:_addComponent("/Script/Engine.PointLightComponent")
        if light then
            U.ok(light, "SetMobility", 2)
            U.ok(light, "SetIntensity", self.cfg.LightIntensity * (self.lightScale or 1))
            local c = self.cfg.LightColor
            U.ok(light, "SetLightColor", { R = c.R / 255, G = c.G / 255, B = c.B / 255, A = 1 }, true)
            U.ok(light, "SetAttenuationRadius", self.cfg.LightRadius)
            U.ok(light, "SetCastShadows", false)
            U.ok(light, "K2_SetRelativeLocationAndRotation", { X = 0, Y = 0, Z = -12 }, { Pitch = 0, Yaw = 0, Roll = 0 }, false, {}, true)
            self.light = light
            self.report.light = "ok"
        else
            self.report.light = "missing"
        end
    end

    if type(self.cfg.TrailNiagara) == "string" and self.cfg.TrailNiagara ~= "" then
        local sys = U.load(self.cfg.TrailNiagara)
        local fx = sys and self:_addComponent("/Script/Niagara.NiagaraComponent")
        if fx then
            U.ok(fx, "SetAsset", sys, true)
            U.ok(fx, "Activate", true)
            self.trail = fx
            self.report.trail = "ok"
        else
            self.report.trail = "加载失败"
        end
    end
    self:applyTransforms(0, { X = 1, Y = 1, Z = 1 })
end

-- 体素模型：每种颜色一个“实例化网格”组件，几百个小方块也只占几个组件，每帧不增加任何调用
function Body:_buildVoxels(material)
    local vx = self.skin.voxel
    local cube = firstMesh("cube")
    if not cube then self.report.voxels = "cube missing"; return end
    local size = vx.size or 2.5
    local k = size / 100
    local total, mode = 0, "ism"
    for key, cells in pairs(vx.groups) do
        local ism = self:_addComponent("/Script/Engine.InstancedStaticMeshComponent")
        local okIsm = ism and U.call(ism, "SetStaticMesh", cube) ~= false
        if okIsm then
            U.ok(ism, "SetCollisionEnabled", 0)
            U.ok(ism, "SetCastShadow", false)
            self:_paint(ism, self.colors[key], material)
            local added = 0
            for i = 1, #cells - 2, 3 do
                local t = { Translation = { X = cells[i] * size, Y = cells[i + 1] * size, Z = cells[i + 2] * size },
                    Rotation = { X = 0, Y = 0, Z = 0, W = 1 }, Scale3D = { X = k, Y = k, Z = k } }
                local r = U.call(ism, "AddInstance", t, false)
                if r == nil and added == 0 then break end
                added = added + 1
            end
            if added > 0 then
                total = total + added
                self.parts[#self.parts + 1] = { def = { name = "voxel_" .. key, color = key, loc = { 0, 0, 0 }, rot = { 0, 0, 0 }, scale = { 1, 1, 1 } }, comp = ism, voxel = true }
            else
                okIsm = false
                U.ok(ism, "K2_DestroyComponent", ism)
            end
        end
        if not okIsm then
            -- 实例化组件不可用：退回成一个方块一个组件（最多 300 个，太多会影响性能）
            mode = "single"
            for i = 1, #cells - 2, 3 do
                if total >= 300 then break end
                local comp = self:_addComponent("/Script/Engine.StaticMeshComponent")
                if not comp then break end
                U.ok(comp, "SetMobility", 2)
                U.call(comp, "SetStaticMesh", cube)
                U.ok(comp, "SetCollisionEnabled", 0)
                U.ok(comp, "SetCastShadow", false)
                self:_paint(comp, self.colors[key], material)
                U.ok(comp, "K2_SetRelativeLocationAndRotation", { X = cells[i] * size, Y = cells[i + 1] * size, Z = cells[i + 2] * size },
                    { Pitch = 0, Yaw = 0, Roll = 0 }, false, {}, true)
                U.ok(comp, "SetRelativeScale3D", { X = k, Y = k, Z = k })
                self.parts[#self.parts + 1] = { def = { name = "voxel", color = key, loc = { 0, 0, 0 }, rot = { 0, 0, 0 }, scale = { k, k, k } }, comp = comp, voxel = true }
                total = total + 1
            end
        end
    end
    self.report.voxels = total .. "（" .. mode .. "）"
end

-- 换颜色（陪伴程序切换角色时会发来）
function Body:setColors(colors)
    for k, v in pairs(colors) do self.userColors[k] = v end
    if self.skin then return end
    for k, v in pairs(colors) do self.colors[k] = v end
    local material = firstMaterial()
    for _, p in ipairs(self.parts) do
        if p.def.color then self:_paint(p.comp, self.colors[p.def.color], material) end
    end
end

-- 旋转后部件本地 +Z 轴在父空间里的方向（虚幻 FRotationMatrix 的 Z 轴）
local function zAxis(pitch, yaw, roll)
    local sp, cp = math.sin(math.rad(pitch)), math.cos(math.rad(pitch))
    local sy, cy = math.sin(math.rad(yaw)), math.cos(math.rad(yaw))
    local sr, cr = math.sin(math.rad(roll)), math.cos(math.rad(roll))
    return -(cr * sp * cy + sr * sy), cy * sr - cr * sp * sy, cr * cp
end
Body.zAxis = zAxis

-- 带 hinge 标记的部件：loc 是“根部”（本地 -Z 端），绕根部转动；返回部件中心位置
local function hingeCenter(d, pitch, yaw, roll)
    local half = d.scale[3] * 50
    local zx, zy, zz = zAxis(pitch, yaw, roll)
    return { X = d.loc[1] + zx * half, Y = d.loc[2] + zy * half, Z = d.loc[3] + zz * half }
end
Body.hingeCenter = hingeCenter

-- 高清模型整体的动作：翅膀角度 w（度）→ 轻微侧摆和上下浮动；说话挤压 hs 作用在整体上（幅度减半，免得变形太夸张）
function Body.hdBreath(w, hs, sway)
    local roll = w * sway
    local pitch = -math.abs(w) * sway * 0.3
    local h = math.rad(roll) / 2
    local q = { X = math.sin(h), Y = 0, Z = 0, W = math.cos(h) }   -- 绕 X 轴（前方）转 = 左右摇摆
    local hp = math.rad(pitch) / 2
    -- 先摆后俯仰：两个四元数相乘（q * qp）
    local qp = { X = 0, Y = math.sin(hp), Z = 0, W = math.cos(hp) }
    local r = {
        X = q.W * qp.X + q.X * qp.W + q.Y * qp.Z - q.Z * qp.Y,
        Y = q.W * qp.Y - q.X * qp.Z + q.Y * qp.W + q.Z * qp.X,
        Z = q.W * qp.Z + q.X * qp.Y - q.Y * qp.X + q.Z * qp.W,
        W = q.W * qp.W - q.X * qp.X - q.Y * qp.Y - q.Z * qp.Z,
    }
    local function half(v) return 1 + ((v or 1) - 1) * 0.5 end
    return {
        Translation = { X = 0, Y = 0, Z = w * sway * 0.15 },
        Rotation = r,
        Scale3D = { X = half(hs.X), Y = half(hs.Y), Z = half(hs.Z) },
    }
end

-- 每帧调用：翅膀角度、头部挤压
function Body:applyTransforms(wing, headScale, glow)
    for _, p in ipairs(self.parts) do
        local d = p.def
        if p.hd then
            -- 高清模型是一整块，没有能单独扇的翅膀：整体跟着扇翅节奏轻轻摇摆、上下浮动，说话时一缩一缩（每帧 1 次引擎调用）
            if U.valid(p.comp) and self.cfg.HDAnimate ~= false then
                local w = wing or 0
                local sway = self.cfg.HDSway or 0.12
                local hs = headScale or { X = 1, Y = 1, Z = 1 }
                local h = Body.hdBreath(w, hs, sway)
                U.ok(p.comp, "K2_SetRelativeTransform", h, false, {}, true)
            end
            goto continue
        end
        if p.voxel then goto continue end
        -- 静态部件（眼睛、触角等）只摆一次，省掉每帧的引擎调用
        local squash = d.squash or d.name == "head" or d.name == "dress" or d.name == "hair"
        local animated = d.wing or d.lamp or squash
        if U.valid(p.comp) and (animated or not p.placed) then
            p.placed = true
            local roll = d.rot[3]
            if d.wing then
                local amp = d.upper and 1 or 0.75
                roll = roll + d.wing * wing * amp
            end
            if d.hinge then
                -- 绕根部扇动：位置和角度一次设好，和普通翅膀一样每帧一次调用
                p.locSet = true
                U.ok(p.comp, "K2_SetRelativeLocationAndRotation", hingeCenter(d, d.rot[1], d.rot[2], roll),
                    { Pitch = d.rot[1], Yaw = d.rot[2], Roll = roll }, false, {}, true)
            elseif not p.locSet then
                p.locSet = true
                U.ok(p.comp, "K2_SetRelativeLocationAndRotation",
                    { X = d.loc[1], Y = d.loc[2], Z = d.loc[3] },
                    { Pitch = d.rot[1], Yaw = d.rot[2], Roll = roll }, false, {}, true)
            elseif d.wing then
                -- 翅膀每帧只改角度（位置、大小不变），少调用引擎
                U.ok(p.comp, "K2_SetRelativeRotation", { Pitch = d.rot[1], Yaw = d.rot[2], Roll = roll }, false, {}, true)
            end
            if d.wing and p.scaleSet then goto continue end
            p.scaleSet = true
            local sx, sy, sz = d.scale[1], d.scale[2], d.scale[3]
            if squash then
                sx, sy, sz = sx * headScale.X, sy * headScale.Y, sz * headScale.Z
            elseif d.lamp and glow then
                local k = 0.85 + glow * 0.3
                sx, sy, sz = sx * k, sy * k, sz * k
            end
            U.ok(p.comp, "SetRelativeScale3D", { X = sx, Y = sy, Z = sz })
        end
        ::continue::
    end
    if glow and U.valid(self.light) then
        U.ok(self.light, "SetIntensity", (self.cfg.LightIntensity or 0) * (self.lightScale or 1) * (0.55 + glow * 0.6))
    end
end

function Body:place(pos, yaw, pitch, roll, scale, teleport)
    if not self:alive() then return end
    U.ok(self.actor, "K2_SetActorLocationAndRotation", pos, { Pitch = pitch, Yaw = yaw, Roll = roll }, false, {}, teleport == true)
    if scale then U.ok(self.actor, "SetActorScale3D", { X = scale, Y = scale, Z = scale }) end
end

function Body:setHidden(h)
    if not self:alive() or self.hidden == h then return end
    self.hidden = h
    U.ok(self.actor, "SetActorHiddenInGame", h)
end

function Body:destroy()
    if self:alive() then U.ok(self.actor, "K2_DestroyActor") end
    self.actor, self.parts, self.light, self.trail = nil, {}, nil, nil
end

return Body
