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
M.MAX_SECTIONS = 8

-- 能贴图片的引擎材质：{ 路径, 贴图参数名 }。按顺序试，第一个真把贴图挂上的就用它。
M.MATERIALS = {
    { "/Paper2D/DefaultLitSpriteMaterial.DefaultLitSpriteMaterial", "SpriteTexture" },    -- 受光照，有明暗
    { "/Engine/EngineMaterials/Widget3DPassThrough.Widget3DPassThrough", "SlateUI" },      -- 不受光照，颜色原样
    { "/Paper2D/MaskedUnlitSpriteMaterial.MaskedUnlitSpriteMaterial", "SpriteTexture" },
}

-- 读 .spm。返回 { sections = { { tex = 文件名, verts = {...}, normals = {...}, uvs = {...}, tris = {...} } }, tris = 总数 }
-- 出错返回 nil, 原因。纯 Lua，测试里可以直接跑。
function M.parse(data, doubleSided)
    if type(data) ~= "string" or data:sub(1, 4) ~= "SPM1" then return nil, "不是高清模型文件" end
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
            out.sections[#out.sections + 1] = { tex = tex, verts = verts, normals = normals, uvs = uvs, tris = tris, nt = nt }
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

-- 给一段网格找一个能贴图的材质，返回 动态材质, 材质名
local function texturedMaterial(comp, index, tex, cfg)
    local list = M.MATERIALS
    if type(cfg.HDMaterial) == "string" and cfg.HDMaterial ~= "" and cfg.HDMaterial ~= "auto" then
        list = { { cfg.HDMaterial, cfg.HDMaterialParam or "Texture" } }
    end
    for _, m in ipairs(list) do
        local parent = U.load(m[1])
        if parent then
            local mid = U.call(comp, "CreateDynamicMaterialInstance", index, parent, FName("None"))
            if U.valid(mid) then
                U.ok(mid, "SetTextureParameterValue", FName(m[2]), tex)
                local got = U.call(mid, "K2_GetTextureParameterValue", FName(m[2]))
                if U.valid(got) then return mid, m[1] end
            end
        end
    end
    return nil
end

-- 在 body 上画高清模型。成功返回 组件, 说明；失败返回 nil, 原因（调用方退回小方块）
function M.build(body, skin, world, cfg)
    if not (skin and skin.hd and skin.dir) then return nil, "没有高清模型" end
    if not safeFile(skin.hd) then return nil, "文件名不对" end
    local t0 = os.clock()
    local data = readFile(skin.dir .. skin.hd)
    if not data then return nil, "读不到 " .. skin.dir .. skin.hd end
    local mesh, err = M.parse(data, cfg.HDDoubleSided ~= false)
    if not mesh then return nil, err end
    local comp, cerr = body:_addComponent("/Script/ProceduralMeshComponent.ProceduralMeshComponent")
    if not comp then return nil, "程序网格组件加不上：" .. tostring(cerr) end
    U.ok(comp, "SetCollisionEnabled", 0)
    U.ok(comp, "SetCastShadow", false)
    local rl = U.find("/Script/Engine.Default__KismetRenderingLibrary")
    local used, plain = nil, 0
    for i, sec in ipairs(mesh.sections) do
        local idx = i - 1
        local ok, e = pcall(function()
            comp:CreateMeshSection_LinearColor(idx, sec.verts, sec.tris, sec.normals, sec.uvs, {}, {}, {}, {}, {}, false, false)
        end)
        if not ok then
            U.ok(comp, "K2_DestroyComponent", comp)
            return nil, "画网格出错：" .. tostring(e)
        end
        local tex = nil
        if rl and safeFile(sec.tex) then
            local okt, t = pcall(function() return rl:ImportFileAsTexture2D(world, skin.dir .. sec.tex) end)
            if okt and U.valid(t) then tex = t end
        end
        local mid, name = nil, nil
        if tex then mid, name = texturedMaterial(comp, idx, tex, cfg) end
        if mid then used = name else plain = plain + 1 end
    end
    local n = U.call(comp, "GetNumSections")
    if n == 0 then
        U.ok(comp, "K2_DestroyComponent", comp)
        return nil, "网格段数是 0"
    end
    local note = string.format("%d 段、%d 个三角形，用时 %.1f 秒，材质 %s", #mesh.sections, mesh.tris, os.clock() - t0,
        used and used:match("([^/.]+)$") or "（没有能贴图的材质，显示成灰色）")
    if plain > 0 and used then note = note .. "，" .. plain .. " 段没贴上图" end
    return comp, note, used ~= nil
end

return M
