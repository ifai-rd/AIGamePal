-- 开发者探测工具：查游戏里有哪些引擎能力和现成资源可以给精灵用。
-- 不影响正常游玩：只有收到 inbox 指令 `probe <项目>` 时才运行，结果写到 runtime/probe.txt（和 probe_assets.txt）。
--   probe mesh     能不能在运行时用顶点数据生成网格（换模型的关键：玩家自己的 .glb/.obj 不用 UE 编辑器打包）
--   probe assets   列出游戏里所有静态模型、骨骼模型、特效、动画资源的路径（找“现成模型”换皮用）
--   probe loaded   只列当前已加载的模型/特效（assets 失败时的后备）
--   probe tex      能不能在运行时读图片当贴图、有没有带贴图参数的材质（换模型支持贴图的关键）
local U = require("util")

local Probe = {}

local function writer(path)
    local f = io.open(path, "ab")
    return function(k, v)
        local line = os.date("%H:%M:%S ") .. tostring(k) .. "\t" .. tostring(v)
        U.log("probe " .. line)
        if f then f:write(line, "\n"); f:flush() end
    end, function() if f then f:close() end end
end

local function rel()
    return {
        Translation = { X = 0, Y = 0, Z = 40 },
        Rotation = { X = 0, Y = 0, Z = 0, W = 1 },
        Scale3D = { X = 1, Y = 1, Z = 1 },
    }
end

-- 一个四面体：4 个顶点、4 个三角形、每个顶点一种颜色
local V = { { X = 0, Y = 0, Z = 30 }, { X = 15, Y = 0, Z = 5 }, { X = -8, Y = 13, Z = 5 }, { X = -8, Y = -13, Z = 5 } }
local T = { 0, 1, 2, 0, 2, 3, 0, 3, 1, 1, 3, 2 }
local C = { { R = 1, G = 0.2, B = 0.2, A = 1 }, { R = 0.2, G = 1, B = 0.2, A = 1 }, { R = 0.2, G = 0.2, B = 1, A = 1 }, { R = 1, G = 1, B = 0.2, A = 1 } }

local function testProcMesh(actor, out)
    local cls = U.find("/Script/ProceduralMeshComponent.ProceduralMeshComponent")
    out("pmc.class", cls and "found" or "missing")
    if not cls then return end
    local comp, err = U.call(actor, "AddComponentByClass", cls, false, rel(), false)
    out("pmc.comp", U.valid(comp) and "ok" or tostring(err))
    if not U.valid(comp) then return end
    -- UE5 的签名：Section, Vertices, Triangles, Normals, UV0, UV1, UV2, UV3, VertexColors, Tangents, bCreateCollision, bSRGBConversion
    local ok, e = pcall(function()
        comp:CreateMeshSection_LinearColor(0, V, T, {}, {}, {}, {}, {}, C, {}, false, false)
    end)
    out("pmc.create(ue5)", ok and "ok" or tostring(e))
    if not ok then
        ok, e = pcall(function() comp:CreateMeshSection_LinearColor(0, V, T, {}, {}, C, {}, false) end)
        out("pmc.create(ue4)", ok and "ok" or tostring(e))
    end
    out("pmc.sections", U.call(comp, "GetNumSections"))
    -- 顶点色材质：引擎自带的调试材质不一定被打包，逐个试
    for _, p in ipairs({
        "/Engine/EngineDebugMaterials/VertexColorMaterial.VertexColorMaterial",
        "/Engine/EngineDebugMaterials/VertexColorViewMode_ColorOnly.VertexColorViewMode_ColorOnly",
        "/Engine/EngineMaterials/VertexColorMaterial.VertexColorMaterial",
        "/Engine/BasicShapes/BasicShapeMaterial.BasicShapeMaterial",
    }) do
        local m = U.load(p)
        out("material " .. p, m and "found" or "missing")
        if m and not Probe.vcMat then
            Probe.vcMat = p
            out("pmc.setMaterial", U.ok(comp, "SetMaterial", 0, m) and "ok" or "fail")
        end
    end
    Probe.pmc = comp
end

local function testDynMesh(actor, out)
    local cls = U.find("/Script/GeometryFramework.DynamicMeshComponent")
    local lib = U.find("/Script/GeometryScriptingCore.Default__GeometryScriptLibrary_MeshBasicEditFunctions")
    out("dyn.class", cls and "found" or "missing")
    out("dyn.lib", lib and "found" or "missing")
    if not (cls and lib) then return end
    local comp = U.call(actor, "AddComponentByClass", cls, false, rel(), false)
    out("dyn.comp", U.valid(comp) and "ok" or "fail")
    if not U.valid(comp) then return end
    local mesh = U.call(comp, "GetDynamicMesh")
    out("dyn.mesh", U.valid(mesh) and "ok" or "fail")
    if not U.valid(mesh) then return end
    local ok, e = pcall(function()
        for _, v in ipairs(V) do lib:AddVertexToMesh(mesh, v, {}, nil) end
        for i = 1, #T, 3 do
            lib:AddTriangleToMesh(mesh, { X = T[i], Y = T[i + 1], Z = T[i + 2] }, {}, 0, false, nil)
        end
    end)
    out("dyn.add", ok and "ok" or tostring(e))
    local q = U.find("/Script/GeometryScriptingCore.Default__GeometryScriptLibrary_MeshQueryFunctions")
    if q then
        out("dyn.vertexCount", U.call(q, "GetVertexCount", mesh))
        out("dyn.triangleCount", U.call(q, "GetNumTriangleIDs", mesh))
    end
end

local function className(o)
    local ok, s = pcall(function() return o:GetClass():GetFName():ToString() end)
    return ok and s or "?"
end

local function fullName(o)
    local ok, s = pcall(function() return o:GetFullName() end)
    return ok and s or "?"
end

local WANT = { StaticMesh = true, SkeletalMesh = true, NiagaraSystem = true, AnimSequence = true, ParticleSystem = true,
    Material = true, MaterialInstanceConstant = true }

-- 运行时贴图：KismetRenderingLibrary.ImportFileAsTexture2D 读 png，再找一个带贴图参数的材质贴上去
local TEX_MATERIALS = {  -- { 路径, 贴图参数名 }
    { "/Engine/EngineMaterials/Widget3DPassThrough_Opaque.Widget3DPassThrough_Opaque", "SlateUI" },
    { "/Engine/EngineMaterials/Widget3DPassThrough_Masked.Widget3DPassThrough_Masked", "SlateUI" },
    { "/Engine/EngineMaterials/Widget3DPassThrough_Translucent.Widget3DPassThrough_Translucent", "SlateUI" },
    { "/Engine/EngineMaterials/Widget3DPassThrough.Widget3DPassThrough", "SlateUI" },
    { "/Engine/EngineMaterials/DefaultTextMaterialOpaque.DefaultTextMaterialOpaque", "Texture" },
    { "/Engine/EngineResources/DefaultTexture.DefaultTexture", nil },
}

local function testTexture(S, runtime, out)
    local lib = U.find("/Script/Engine.Default__KismetRenderingLibrary")
    out("tex.lib", lib and "found" or "missing")
    local png = runtime .. "/probe_tex.png"
    local fh = io.open(png, "rb")
    out("tex.png", fh and "present" or "missing (put any png there)")
    if fh then fh:close() end
    local tex
    local actor = S.body and S.body.actor
    if lib and fh and U.valid(actor) then
        local ok, t = pcall(function() return lib:ImportFileAsTexture2D(actor, png) end)
        tex = ok and U.valid(t) and t or nil
        out("tex.import", tex and ("ok " .. tostring(U.call(tex, "Blueprint_GetSizeX")) .. "x" .. tostring(U.call(tex, "Blueprint_GetSizeY"))) or tostring(t))
    end
    local pmc = U.find("/Script/ProceduralMeshComponent.ProceduralMeshComponent")
    local comp = U.valid(actor) and pmc and U.call(actor, "AddComponentByClass", pmc, false, rel(), false)
    if U.valid(comp) then
        local UV = { { X = 0, Y = 0 }, { X = 1, Y = 0 }, { X = 0, Y = 1 }, { X = 1, Y = 1 } }
        pcall(function() comp:CreateMeshSection_LinearColor(0, V, T, {}, UV, {}, {}, {}, C, {}, false, false) end)
    end
    for _, m in ipairs(TEX_MATERIALS) do
        local mat = U.load(m[1])
        local line = mat and "found" or "missing"
        if mat and m[2] and tex and U.valid(comp) then
            local mid = U.call(comp, "CreateDynamicMaterialInstance", 0, mat, FName("None"))
            if U.valid(mid) then
                local ok = U.ok(mid, "SetTextureParameterValue", FName(m[2]), tex)
                line = line .. " setTexture=" .. tostring(ok)
            end
        end
        out("tex.material " .. m[1], line)
    end
end

local function listLoaded(path, out)
    local f = io.open(path, "wb")
    local n = 0
    for cls in pairs(WANT) do
        local ok, all = pcall(FindAllOf, cls)
        if ok and all then
            for _, o in ipairs(all) do
                if f then f:write(cls, "\t", fullName(o), "\n") end
                n = n + 1
            end
        end
    end
    if f then f:close() end
    out("loaded.count", n)
end

local function listRegistry(path, out)
    local reg
    for _, name in ipairs({ "AssetRegistryImpl" }) do
        local ok, r = pcall(FindFirstOf, name)
        if ok and U.valid(r) then reg = r end
    end
    out("registry", reg and fullName(reg) or "missing")
    if not reg then return false end
    local result = {}
    local ok, e = pcall(function() return reg:GetAssetsByPath(FName("/Game"), result, true, false) end)
    out("registry.call", ok and "ok" or tostring(e))
    local n, kept = 0, 0
    local f = io.open(path, "wb")
    local ok2, e2 = pcall(function()
        result:ForEach(function(_, elem)
            n = n + 1
            local a = elem:get()
            local cls = "?"
            pcall(function() cls = a.AssetClassPath.AssetName:ToString() end)
            if cls == "?" then pcall(function() cls = a.AssetClass:ToString() end) end
            if WANT[cls] then
                local pkg = "?"
                pcall(function() pkg = a.PackageName:ToString() .. "." .. a.AssetName:ToString() end)
                if f then f:write(cls, "\t", pkg, "\n") end
                kept = kept + 1
            end
        end)
    end)
    if f then f:close() end
    out("registry.iterate", ok2 and "ok" or tostring(e2))
    out("registry.assets", n)
    out("registry.kept", kept)
    return ok2 and n > 0
end

function Probe.run(S, what, runtime)
    local out, close = writer(runtime .. "/probe.txt")
    out("probe", what or "?")
    local ok, e = pcall(function()
        if what == "mesh" then
            local actor = S.body and S.body.actor
            if not U.valid(actor) then out("error", "精灵还没生成（先进游戏读档）"); return end
            testProcMesh(actor, out)
            testDynMesh(actor, out)
        elseif what == "assets" then
            if not listRegistry(runtime .. "/probe_assets.txt", out) then
                listLoaded(runtime .. "/probe_assets.txt", out)
            end
        elseif what == "tex" then
            testTexture(S, runtime, out)
        elseif what == "loaded" then
            listLoaded(runtime .. "/probe_loaded.txt", out)
        else
            out("error", "未知项目：" .. tostring(what))
        end
    end)
    if not ok then out("error", e) end
    out("done", what)
    close()
end

return Probe
