-- 高清模型：把设置页导入时存下的 .spm 网格文件（原模型的三角形 + 贴图）直接画进游戏，不再拼小方块。
-- 用的是游戏自带的“程序生成网格”组件（ProceduralMeshComponent）和“运行时读图片”（ImportFileAsTexture2D），
-- 2026-12-12 在实机上检查过两样都有（PR #52）。只在生成精灵时跑一次，平时每帧不多一次引擎调用。
--
-- .spm 格式见 companion/spiritpal/skins.py 的 export_hd：
--   "SPM1" u32 段数；每段：u32 顶点数 u32 三角形数 u16 名字长度 + 贴图文件名，
--   顶点 × 8 个 f32（位置 xyz、法线 xyz、uv），三角形 × 3 个 u32
local U = require("util")

local M = {}

M.MAX_TRIS = 60000
M.MAX_SECTIONS = 16

-- 能贴图片的材质，按顺序试，第一个真把贴图挂上的就用它：
--   1. 受光照的（有明暗，和游戏场景融在一起）：Paper2D 的精灵材质（游戏没带 Paper2D 就没有），再在游戏自己已加载的材质里找
--      “不透明 / 遮罩、受光照、有一个底色贴图参数”的通用材质；
--   2. 都没有才用不受光照的 Widget3DPassThrough（颜色原样，但在亮处会显得发白，12-12 实机就是这样）。
M.LIT = {
    { "/Paper2D/DefaultLitSpriteMaterial.DefaultLitSpriteMaterial", "SpriteTexture" },
}
M.UNLIT = {
    { "/Engine/EngineMaterials/Widget3DPassThrough.Widget3DPassThrough", "SlateUI" },
    { "/Paper2D/MaskedUnlitSpriteMaterial.MaskedUnlitSpriteMaterial", "SpriteTexture" },
}
-- 游戏材质里“底色贴图”参数常见的名字（只试这些，免得把颜色贴进法线、粗糙度之类的参数）
M.BASE_PARAMS = { "BaseColor", "Base Color", "BaseColorTexture", "BaseColorMap", "BaseColor_Texture", "Albedo",
    "AlbedoTexture", "Diffuse", "DiffuseTexture", "DiffuseMap", "Base_Color", "BaseTexture", "Tex_BaseColor",
    "T_BaseColor", "ColorTexture", "MainTex", "Texture" }
-- 名字里有这些的材质不用（地形、植被、水、头发眼睛、贴花、界面、后处理之类要特殊网格或会很怪）
M.SKIP_WORDS = { "landscape", "terrain", "foliage", "grass", "tree", "water", "ocean", "sky", "cloud", "hair", "eye",
    "decal", "ui", "widget", "hud", "post", "pp_", "font", "text", "particle", "fx", "niagara", "cascade", "volume",
    "fog", "glass", "translucent", "skin", "debug", "editor", "preview", "wireframe",
    "basepbr" }   -- BasePBR：12-12 实机读得到 BaseColor 参数，但贴图不参与出色，整只纯白
M.MAX_SCAN = 400       -- 最多看多少个已加载的材质
M.MAX_TRY = 30         -- 最多真去试多少个

local function lower(s) return type(s) == "string" and s:lower() or "" end

local function skipName(name)
    local n = lower(name)
    for _, w in ipairs(M.SKIP_WORDS) do
        if n:find(w, 1, true) then return true end
    end
    return false
end

-- 在游戏已加载的材质里挑候选：表面材质、不透明或遮罩、默认受光照模型；名字像“通用 / 母材质”的排前面
function M.scanLit()
    if M._scanned then return M._scanned end
    local out = {}
    M._scanned = out
    if type(FindAllOf) ~= "function" then return out end
    local ok, all = pcall(FindAllOf, "Material")
    if not ok or type(all) ~= "table" then return out end
    local scored = {}
    for i, m in ipairs(all) do
        if i > M.MAX_SCAN then break end
        if U.valid(m) then
            local path = U.str(U.call(m, "GetFullName")) or ""
            local domain = tonumber(U.field(m, "MaterialDomain")) or 0
            local blend = tonumber(U.field(m, "BlendMode")) or 0
            local shading = tonumber(U.field(m, "ShadingModel"))
            if domain == 0 and (blend == 0 or blend == 1) and (shading == nil or shading == 1)
                and path:find("/Game/", 1, true) and not skipName(path) then
                local n = lower(path)
                local score = 0
                for _, w in ipairs({ "master", "base", "standard", "std", "prop", "general", "common", "opaque", "simple", "default" }) do
                    if n:find(w, 1, true) then score = score + 1 end
                end
                scored[#scored + 1] = { m = m, path = path, score = score }
            end
        end
    end
    table.sort(scored, function(a, b) if a.score ~= b.score then return a.score > b.score end return a.path < b.path end)
    for i = 1, math.min(#scored, M.MAX_TRY) do out[#out + 1] = scored[i] end
    return out
end

-- 试着把贴图挂到某个材质的某个参数上：成功返回动态材质
local function tryParent(comp, index, parent, params, tex)
    local mid = U.call(comp, "CreateDynamicMaterialInstance", index, parent, FName("None"))
    if not U.valid(mid) then return nil end
    for _, p in ipairs(params) do
        U.ok(mid, "SetTextureParameterValue", FName(p), tex)
        local got = U.call(mid, "K2_GetTextureParameterValue", FName(p))
        if U.valid(got) and (U.addr(got) == nil or U.addr(got) == U.addr(tex)) then return mid, p end
    end
    return nil
end

-- 读 .spm。返回 { sections = { { tex = 文件名, role = 角色("" 表示跟身子), pivot = {X,Y,Z}, verts = {...}, normals = {...},
-- uvs = {...}, tris = {...} } }, tris = 总数 }。SPM2 的部件顶点是相对关节（pivot）存的。
-- 出错返回 nil, 原因。纯 Lua，测试里可以直接跑。
function M.parse(data, doubleSided)
    local magic = type(data) == "string" and data:sub(1, 4) or ""
    if magic ~= "SPM1" and magic ~= "SPM2" then return nil, "不是高清模型文件" end
    local v2 = magic == "SPM2"
    local ok, res = pcall(function()
        local pos = 5
        local nsec
        nsec, pos = string.unpack("<I4", data, pos)
        if nsec < 1 or nsec > M.MAX_SECTIONS then error("段数不对：" .. nsec) end
        local out, total = { sections = {} }, 0
        for _ = 1, nsec do
            local nv, nt, nlen
            nv, nt, nlen, pos = string.unpack("<I4I4I2", data, pos)
            total = total + nt
            if total > M.MAX_TRIS then error("三角形太多：" .. total) end
            if nv < 3 or nv > M.MAX_TRIS * 3 then error("顶点数不对：" .. nv) end
            local tex = data:sub(pos, pos + nlen - 1)
            pos = pos + nlen
            local role, pivot = "", { X = 0, Y = 0, Z = 0 }
            if v2 then
                local rlen
                rlen, pos = string.unpack("<B", data, pos)
                role = data:sub(pos, pos + rlen - 1)
                pos = pos + rlen
                if not role:match("^[%a_]*$") then error("部件名不对") end
                local px, py, pz
                px, py, pz, pos = string.unpack("<fff", data, pos)
                pivot = { X = px, Y = py, Z = pz }
            end
            if pos + nv * 32 + nt * 12 - 1 > #data then error("文件不完整") end
            local verts, normals, uvs = {}, {}, {}
            for i = 1, nv do
                local x, y, z, nx, ny, nz, u, v
                x, y, z, nx, ny, nz, u, v, pos = string.unpack("<ffffffff", data, pos)
                verts[i] = { X = x, Y = y, Z = z }
                normals[i] = { X = nx, Y = ny, Z = nz }
                uvs[i] = { X = u, Y = v }
            end
            local tris, n = {}, 0
            for _ = 1, nt do
                local a, b, c
                a, b, c, pos = string.unpack("<I4I4I4", data, pos)
                if a >= nv or b >= nv or c >= nv then error("顶点下标越界") end
                tris[n + 1], tris[n + 2], tris[n + 3] = a, b, c
                n = n + 3
            end
            if doubleSided then
                -- 再画一遍反面：不管模型的正反面朝向是哪种约定，从外面都看得见
                for i = 1, nt * 3, 3 do
                    tris[n + 1], tris[n + 2], tris[n + 3] = tris[i], tris[i + 2], tris[i + 1]
                    n = n + 3
                end
            end
            out.sections[#out.sections + 1] = { tex = tex, role = role, pivot = pivot, verts = verts, normals = normals,
                uvs = uvs, tris = tris, nt = nt }
        end
        out.tris = total
        return out
    end)
    if not ok then return nil, tostring(res) end
    return res
end

local function readFile(path)
    local f = io.open(path, "rb")
    if not f then return nil end
    local t = f:read("*a")
    f:close()
    return t
end

local function safeFile(name)
    return type(name) == "string" and name ~= "" and #name <= 200 and not name:find("[/\\:]") and not name:find("%.%.")
end

-- 材质有哪些参数（引擎不提供列出全部参数的接口，只能按常见名字试）：贴图参数读回来不是空的就算有；
-- 数值参数记下默认值不是 0 的。写进日志，方便实机对比“为什么发白”。
M.PROBE_TEX = { "BaseColor", "Base Color", "BaseColorTexture", "BaseColorMap", "Albedo", "Diffuse", "Texture", "MainTex",
    "Normal", "NormalMap", "NormalTexture", "ORM", "ARM", "RMA", "MRA", "Mask", "MaskMap", "MaskTexture", "Roughness",
    "RoughnessMap", "Metallic", "MetallicMap", "Specular", "AO", "AmbientOcclusion", "Emissive", "EmissiveMap", "Height",
    "Opacity", "OpacityMask", "Detail", "DetailNormal" }
M.PROBE_SCALAR = { "Roughness", "RoughnessMult", "RoughnessScale", "Metallic", "Metalness", "MetallicMult", "Specular",
    "SpecularMult", "Brightness", "BaseColorMult", "BaseColorIntensity", "Saturation", "Contrast", "EmissiveIntensity",
    "Emissive", "Opacity", "NormalIntensity", "NormalStrength", "AO", "AOIntensity", "Tint", "Desaturation", "Fresnel",
    "RimIntensity", "SubsurfaceIntensity" }
M.PROBE_VECTOR = { "BaseColorTint", "Tint", "Color", "BaseColor", "Emissive", "EmissiveColor", "RimColor", "FresnelColor" }

function M.describe(mid)
    local tex, sc, vec = {}, {}, {}
    for _, n in ipairs(M.PROBE_TEX) do
        local t = U.call(mid, "K2_GetTextureParameterValue", FName(n))
        if U.valid(t) then
            local nm = U.str((U.call(t, "GetName"))) or "?"
            tex[#tex + 1] = n .. "=" .. nm
        end
    end
    for _, n in ipairs(M.PROBE_SCALAR) do
        local v = (U.call(mid, "K2_GetScalarParameterValue", FName(n)))
        v = tonumber(v)
        if v and v ~= 0 then sc[#sc + 1] = string.format("%s=%.2f", n, v) end
    end
    for _, n in ipairs(M.PROBE_VECTOR) do
        local v = (U.call(mid, "K2_GetVectorParameterValue", FName(n)))
        local r, g, b = v and tonumber(U.field(v, "R")), v and tonumber(U.field(v, "G")), v and tonumber(U.field(v, "B"))
        if r and g and b and (r ~= 0 or g ~= 0 or b ~= 0) then vec[#vec + 1] = string.format("%s=(%.2f,%.2f,%.2f)", n, r, g, b) end
    end
    return "贴图参数 " .. (#tex > 0 and table.concat(tex, " ") or "无") .. "；数值 " .. (#sc > 0 and table.concat(sc, " ") or "无")
        .. "；颜色 " .. (#vec > 0 and table.concat(vec, " ") or "无")
end

-- 给一段网格找一个能贴图的材质，返回 动态材质, 材质名, 是否受光照。找到的组合记下来，后面几段和下次生成直接用
local function texturedMaterial(comp, index, tex, cfg)
    if cfg.HDMaterial == "unlit" then
        -- 手动切到不受光照的材质（对比颜色用）
        for _, m in ipairs(M.UNLIT) do
            local parent = U.load(m[1])
            local mid = parent and tryParent(comp, index, parent, { m[2] }, tex)
            if mid then return mid, m[1], false end
        end
        return nil
    end
    if type(cfg.HDMaterial) == "string" and cfg.HDMaterial ~= "" and cfg.HDMaterial ~= "auto" then
        local parent = U.load(cfg.HDMaterial)
        local mid = parent and tryParent(comp, index, parent, { cfg.HDMaterialParam or "Texture" }, tex)
        if mid then return mid, cfg.HDMaterial, cfg.HDMaterialLit ~= false end
        return nil
    end
    if M.chosen then
        local mid = tryParent(comp, index, M.chosen.parent, { M.chosen.param }, tex)
        if mid then return mid, M.chosen.path, M.chosen.lit end
    end
    local function remember(mid, parent, param, path, lit)
        M.chosen = { parent = parent, param = param, path = path, lit = lit }
        return mid, path, lit
    end
    if cfg.HDPreferLit ~= false then
        for _, m in ipairs(M.LIT) do
            local parent = U.load(m[1])
            local mid = parent and tryParent(comp, index, parent, { m[2] }, tex)
            if mid then return remember(mid, parent, m[2], m[1], true) end
        end
        if cfg.HDScanGameMaterials ~= false then
            for _, c in ipairs(M.scanLit()) do
                local mid, p = tryParent(comp, index, c.m, M.BASE_PARAMS, tex)
                if mid then return remember(mid, c.m, p, c.path .. "（" .. p .. "）", true) end
            end
        end
    end
    for _, m in ipairs(M.UNLIT) do
        local parent = U.load(m[1])
        local mid = parent and tryParent(comp, index, parent, { m[2] }, tex)
        if mid then return remember(mid, parent, m[2], m[1], false) end
    end
    return nil
end

-- 在 body 上画高清模型。成功返回 身子组件, 说明, 有没有贴上图, 部件列表 { {comp, role, pivot} }；失败返回 nil, 原因（调用方退回小方块）
function M.build(body, skin, world, cfg)
    if not (skin and skin.hd and skin.dir) then return nil, "没有高清模型" end
    if not safeFile(skin.hd) then return nil, "文件名不对" end
    local t0 = os.clock()
    local data = readFile(skin.dir .. skin.hd)
    if not data then return nil, "读不到 " .. skin.dir .. skin.hd end
    local mesh, err = M.parse(data, cfg.HDDoubleSided ~= false)
    if not mesh then return nil, err end
    local function newComp()
        local c, cerr = body:_addComponent("/Script/ProceduralMeshComponent.ProceduralMeshComponent")
        if c then
            U.ok(c, "SetCollisionEnabled", 0)
            U.ok(c, "SetCastShadow", false)
        end
        return c, cerr
    end
    local comp, cerr = newComp()
    if not comp then return nil, "程序网格组件加不上：" .. tostring(cerr) end
    local rl = U.find("/Script/Engine.Default__KismetRenderingLibrary")
    local used, plain = nil, 0
    local srgbNote = nil
    local usedLit = nil
    local paramNote = nil
    local texCache = {}
    local function loadTex(file)
        if texCache[file] ~= nil then return texCache[file] or nil end
        local tex = nil
        if rl and safeFile(file) then
            local okt, t = pcall(function() return rl:ImportFileAsTexture2D(world, skin.dir .. file) end)
            if okt and U.valid(t) then tex = t end
        end
        if tex then
            -- 颜色发白多半是贴图的 sRGB 标记不对（颜色被当成线性值，中间调整体变亮）。记下来，并按配置改
            local was = U.field(tex, "SRGB")
            srgbNote = "贴图 sRGB=" .. tostring(was)
            local want = cfg.HDTextureSRGB
            if want == nil then want = true end
            if want ~= "keep" and was ~= nil and was ~= want then
                local okw = pcall(function() tex.SRGB = want end)
                U.ok(tex, "UpdateResource")
                srgbNote = srgbNote .. (okw and ("→" .. tostring(want)) or "（改不了）")
            end
        end
        texCache[file] = tex or false
        return tex
    end
    -- 画一段并贴图。出错返回错误信息
    local function addSection(c, idx, sec, verts)
        local ok, e = pcall(function()
            -- 贴图坐标四个通道都填同一份：有的游戏材质从第 2、3 套坐标取底色，空着就会整只一个颜色（12-12 实机纯白）
            local extra = cfg.HDAllUVChannels ~= false and sec.uvs or {}
            c:CreateMeshSection_LinearColor(idx, verts or sec.verts, sec.tris, sec.normals, sec.uvs, extra, extra, extra, {}, {}, false, false)
        end)
        if not ok then return "画网格出错：" .. tostring(e) end
        local tex = loadTex(sec.tex)
        local mid, name, lit = nil, nil, nil
        if tex then mid, name, lit = texturedMaterial(c, idx, tex, cfg) end
        if mid and lit and not paramNote then
            local okd, d = pcall(M.describe, mid)   -- 先记下母材质原来的参数，再改
            paramNote = okd and d or ("参数读不出：" .. tostring(d))
        end
        if mid and lit then
            -- 受光照材质：调成哑光、不反光（游戏母材质默认值可能偏亮偏滑，看起来发白）。没有这些参数也不要紧
            for pname, v in pairs({ Roughness = cfg.HDRoughness or 0.85, Specular = cfg.HDSpecular or 0.2, Metallic = 0,
                                    Metalness = 0, RoughnessMult = 1, SpecularMult = 0.4 }) do
                U.ok(mid, "SetScalarParameterValue", FName(pname), v)
            end
        end
        if mid then used, usedLit = name, lit else plain = plain + 1 end
        return nil
    end
    -- 部件（头、手、翅膀……）：各自一个组件，挂在身子上、放在关节处，游戏里单独摆动；超过 HDMaxParts 个的并回身子
    local maxParts = cfg.HDParts == false and 0 or (cfg.HDMaxParts or 6)
    local parts, mainIdx = {}, 0
    for _, sec in ipairs(mesh.sections) do
        local verts = sec.verts
        local asPart = sec.role ~= "" and #parts < maxParts
        if asPart then
            local pc = newComp()
            if pc and U.ok(pc, "K2_AttachToComponent", comp, FName("None"), 0, 0, 0, false) then
                local err = addSection(pc, 0, sec)
                if err then
                    U.ok(pc, "K2_DestroyComponent", pc)
                    asPart = false
                else
                    U.ok(pc, "K2_SetRelativeLocationAndRotation", sec.pivot, { Pitch = 0, Yaw = 0, Roll = 0 }, false, {}, true)
                    parts[#parts + 1] = { comp = pc, role = sec.role, pivot = sec.pivot }
                end
            else
                if pc then U.ok(pc, "K2_DestroyComponent", pc) end
                asPart = false
            end
        end
        if not asPart then
            if sec.role ~= "" then
                -- 并回身子：顶点从“相对关节”换回“相对模型中心”
                local p = sec.pivot
                verts = {}
                for i, v in ipairs(sec.verts) do verts[i] = { X = v.X + p.X, Y = v.Y + p.Y, Z = v.Z + p.Z } end
            end
            local err = addSection(comp, mainIdx, sec, verts)
            if err then
                for _, pt in ipairs(parts) do U.ok(pt.comp, "K2_DestroyComponent", pt.comp) end
                U.ok(comp, "K2_DestroyComponent", comp)
                return nil, err
            end
            mainIdx = mainIdx + 1
        end
    end
    local n = U.call(comp, "GetNumSections")
    if n == 0 and #parts == 0 then
        U.ok(comp, "K2_DestroyComponent", comp)
        return nil, "网格段数是 0"
    end
    local note = string.format("%d 段、%d 个三角形，用时 %.1f 秒，材质 %s", #mesh.sections, mesh.tris, os.clock() - t0,
        used and ((used:match("([^/.]+)$") or used) .. (usedLit and "（受光照）" or "（不受光照）")) or "（没有能贴图的材质，显示成灰色）")
    if plain > 0 and used then note = note .. "，" .. plain .. " 段没贴上图" end
    if srgbNote then note = note .. "，" .. srgbNote end
    if #parts > 0 then
        local names = {}
        for _, pt in ipairs(parts) do names[#names + 1] = pt.role end
        note = note .. "，单独动的部件：" .. table.concat(names, " ")
    end
    if paramNote then note = note .. "。材质原来的" .. paramNote end
    return comp, note, used ~= nil, parts
end

return M
