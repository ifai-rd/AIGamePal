-- 玩家自己的模型：读陪伴程序转好的 runtime/model.txt（顶点 + 三角形 + 调色板），
-- 用引擎自带的 ProceduralMeshComponent 当场拼出来。不用 UE 编辑器打包，不改游戏文件。
-- 文件格式（spiritpal/model_import.py 写）：
--   SPMODEL 1
--   p <颜色号> r g b            调色板（0~1）
--   g <部件名> px py pz         部件开始；部件名 body / wingL / wingR，后面是转轴位置（cm）
--   v x y z r g b               顶点（相对转轴，cm）
--   t a b c <颜色号>            三角形（部件内顶点序号，从 0 开始）
local U = require("util")

local Model = {}

local PMC = "/Script/ProceduralMeshComponent.ProceduralMeshComponent"
local MAX_VERTS = 30000

function Model.parse(text)
    if type(text) ~= "string" or not text:find("^SPMODEL 1") then return nil, "不是灵伴模型文件" end
    local m = { palette = {}, groups = {} }
    local g, nv = nil, 0
    for line in text:gmatch("[^\r\n]+") do
        local k = line:sub(1, 2)
        if k == "v " then
            local x, y, z, r, gg, b = line:match("^v (%S+) (%S+) (%S+) (%S+) (%S+) (%S+)")
            if not (g and x) then return nil, "顶点格式错误" end
            g.verts[#g.verts + 1] = { tonumber(x), tonumber(y), tonumber(z), tonumber(r), tonumber(gg), tonumber(b) }
            nv = nv + 1
            if nv > MAX_VERTS then return nil, "顶点太多（上限 " .. MAX_VERTS .. "）" end
        elseif k == "t " then
            local a, b, c, p = line:match("^t (%d+) (%d+) (%d+) ?(%d*)")
            if not (g and a) then return nil, "三角形格式错误" end
            g.tris[#g.tris + 1] = { tonumber(a), tonumber(b), tonumber(c), tonumber(p) or 0 }
        elseif k == "g " then
            local name, px, py, pz = line:match("^g (%S+) (%S+) (%S+) (%S+)")
            if not name then return nil, "部件格式错误" end
            g = { name = name, pivot = { tonumber(px) or 0, tonumber(py) or 0, tonumber(pz) or 0 }, verts = {}, tris = {} }
            m.groups[#m.groups + 1] = g
        elseif k == "p " then
            local i, r, gg, b = line:match("^p (%d+) (%S+) (%S+) (%S+)")
            if i then m.palette[tonumber(i)] = { R = tonumber(r) or 1, G = tonumber(gg) or 1, B = tonumber(b) or 1 } end
        end
    end
    if #m.groups == 0 then return nil, "文件里没有部件" end
    for _, grp in ipairs(m.groups) do
        local n = #grp.verts
        for _, t in ipairs(grp.tris) do
            if t[1] >= n or t[2] >= n or t[3] >= n then return nil, "三角形引用了不存在的顶点（部件 " .. grp.name .. "）" end
        end
    end
    return m
end

-- 把一个部件按颜色拆成几段：每段自己的顶点表（重新编号）和双面三角形
function Model.sections(grp)
    local byColor, order = {}, {}
    for _, t in ipairs(grp.tris) do
        local p = t[4] or 0
        local s = byColor[p]
        if not s then
            s = { color = p, map = {}, V = {}, C = {}, T = {} }
            byColor[p] = s
            order[#order + 1] = p
        end
        local idx = {}
        for i = 1, 3 do
            local vi = t[i]
            local ni = s.map[vi]
            if not ni then
                local v = grp.verts[vi + 1]
                ni = #s.V
                s.map[vi] = ni
                s.V[ni + 1] = { X = v[1], Y = v[2], Z = v[3] }
                s.C[ni + 1] = { R = v[4], G = v[5], B = v[6], A = 1 }
            end
            idx[i] = ni
        end
        local T = s.T
        -- 正反两面都画：不同软件导出的三角形朝向不一样，这样一定看得见
        T[#T + 1] = idx[1]; T[#T + 1] = idx[2]; T[#T + 1] = idx[3]
        T[#T + 1] = idx[1]; T[#T + 1] = idx[3]; T[#T + 1] = idx[2]
    end
    local out = {}
    for _, p in ipairs(order) do out[#out + 1] = byColor[p] end
    return out
end

function Model.read(path)
    local f = io.open(path, "rb")
    if not f then return nil, "没有模型文件 " .. path end
    local s = f:read("*a")
    f:close()
    return Model.parse(s)
end

-- 在 body.actor 上生成。返回生成的部件列表（给 body 当 parts 用），失败返回 nil, err
function Model.build(body, model, material, colorParams)
    local cls = U.find(PMC)
    if not cls then return nil, "这个游戏版本里找不到 ProceduralMeshComponent" end
    local parts = {}
    local function fail(msg)
        for _, p in ipairs(parts) do U.ok(p.comp, "K2_DestroyComponent", p.comp) end
        return nil, msg
    end
    for _, grp in ipairs(model.groups) do
        local comp = body:_addComponent(PMC)
        if not comp then return fail("生成网格组件失败") end
        parts[#parts + 1] = { def = { name = "model_" .. grp.name, loc = grp.pivot, rot = { 0, 0, 0 }, scale = { 1, 1, 1 } }, comp = comp }
        U.ok(comp, "SetCollisionEnabled", 0)
        U.ok(comp, "SetCastShadow", false)
        for si, s in ipairs(Model.sections(grp)) do
            local ok, e = pcall(function()
                comp:CreateMeshSection_LinearColor(si - 1, s.V, s.T, {}, {}, {}, {}, {}, s.C, {}, false, false)
            end)
            if not ok then return fail("CreateMeshSection 失败: " .. tostring(e)) end
            if material then
                local mid = U.call(comp, "CreateDynamicMaterialInstance", si - 1, material, FName("None"))
                local c = model.palette[s.color] or { R = 1, G = 1, B = 1 }
                if U.valid(mid) then
                    for _, p in ipairs(colorParams or {}) do
                        U.ok(mid, "SetVectorParameterValue", FName(p), { R = c.R, G = c.G, B = c.B, A = 1 })
                    end
                else
                    U.ok(comp, "SetMaterial", si - 1, material)
                end
            end
        end
        local def = parts[#parts].def
        if grp.name == "wingL" then def.wing, def.upper = -1, true end
        if grp.name == "wingR" then def.wing, def.upper = 1, true end
    end
    return parts
end

return Model
