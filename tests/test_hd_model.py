"""高清模型：导入 .glb 时存一份 .spm（三角形 + 贴图），游戏里用程序网格画出来；画不出来退回小方块。"""
import pathlib
import sys
import tempfile

import numpy as np
from lupa import lua54

ROOT = pathlib.Path(__file__).resolve().parents[1]
SCRIPTS = ROOT / "game-mod/ue4ss/Mods/SpiritPal/Scripts"
sys.path.insert(0, str(ROOT / "companion"))
from spiritpal import skins  # noqa: E402

import trimesh  # noqa: E402
from PIL import Image  # noqa: E402

tmp = pathlib.Path(tempfile.mkdtemp())


def new_lua():
    L = lua54.LuaRuntime(unpack_returned_tuples=True)
    L.execute(f'package.path = [[{SCRIPTS.as_posix()}/?.lua;]] .. package.path; FName = function(s) return s end')
    return L


# ---- 做一个带贴图的测试模型：方块身体 + 模型左手边（glTF 的 +X）一个小方块当“标记”
body = trimesh.creation.box(extents=(1, 2, 1))
mark = trimesh.creation.box(extents=(0.2, 0.2, 0.2))
mark.apply_translation((0.8, 0.5, 0))
m = trimesh.util.concatenate([body, mark])
uv = np.zeros((len(m.vertices), 2))
uv[:, 0] = 0.25
uv[:, 1] = 0.9           # trimesh 的约定：v 朝上，0.9 是贴图上方
tex = Image.new("RGB", (64, 64), (200, 30, 30))
m.visual = trimesh.visual.TextureVisuals(uv=uv, material=trimesh.visual.material.PBRMaterial(baseColorTexture=tex))
glb = tmp / "测试模型.glb"
m.export(glb)

# ---- 1) Python 导出
out = tmp / "skins"
st = skins.export_hd(glb, out, "测试模型")
assert st["sections"] == 1 and st["tris"] == len(m.faces) and st["textured"] == 1, st
assert (out / "测试模型.spm").exists() and (out / "测试模型_0.png").exists()
assert Image.open(out / "测试模型_0.png").size == (64, 64)
print("导出：", st)

# ---- 2) Lua 读回来
L = new_lua()
HD = L.eval('require("hdmesh")')[0]
data = (out / "测试模型.spm").read_bytes()
raw = data   # lupa 把 bytes 原样当成 Lua 字符串
mesh = HD.parse(raw, False)
assert mesh is not None
sec = mesh.sections[1]
assert sec.tex == "测试模型_0.png", sec.tex
nv = len(sec.verts)
nt = len(sec.tris) // 3
assert nt == len(m.faces) and mesh.tris == len(m.faces)
xs = [sec.verts[i + 1].X for i in range(nv)]
ys = [sec.verts[i + 1].Y for i in range(nv)]
zs = [sec.verts[i + 1].Z for i in range(nv)]
assert abs((max(zs) - min(zs)) - 42) < 0.01, "默认高度 42cm"
assert abs(max(zs) + min(zs)) < 0.01, "原点在模型中心"
# 坐标系：glTF 模型面朝 +Z、左手边是 +X；游戏里面朝 +X、右手边是 +Y → 标记应该在 -Y 一侧
nb = len(body.vertices)   # concatenate 后前面是身体，后面是标记
body_y = sum(ys[:nb]) / nb
mark_y = sum(ys[nb:]) / (nv - nb)
assert nv == len(m.vertices) and mark_y < body_y - 5, ("标记应在左边（-Y）", mark_y, body_y)
# glTF 的 Z（正面）→ 游戏的 X：方块 Z 方向厚 1、Y 方向高 2 → 游戏里 X 范围比 Z 小
assert (max(xs) - min(xs)) < (max(zs) - min(zs))
# 贴图坐标：游戏里 v 朝下，trimesh 里 0.9（上方）→ 0.1
u0, v0 = sec.uvs[1].X, sec.uvs[1].Y
assert abs(u0 - 0.25) < 1e-4 and abs(v0 - 0.1) < 1e-4, (u0, v0)
# 两面都画：三角形数量翻倍，第二份是反过来的
mesh2 = HD.parse(raw, True)
t2 = mesh2.sections[1].tris
assert len(t2) == 2 * len(sec.tris)
n = len(sec.tris)
assert (t2[n + 1], t2[n + 2], t2[n + 3]) == (t2[1], t2[3], t2[2])
print(f"Lua 读回：{nv} 个顶点 {nt} 个三角形，高 {max(zs) - min(zs):.1f}cm，标记在 Y={mark_y:.1f}、身体中心 Y={body_y:.1f}")

# ---- 3) 坏文件不会出错，只返回原因
for bad in (b"", b"XXXX", raw[:40], raw[:-5]):
    r = HD.parse(bad, True)
    assert r[0] is None if isinstance(r, tuple) else r is None, bad[:8]
print("坏文件：都拒绝了")

# ---- 4) 三角形太多：导出时就拒绝，提示选 5000 面
big = trimesh.creation.icosphere(subdivisions=7)   # 327680 面
try:
    big.export(tmp / "big.glb")
    skins.export_hd(tmp / "big.glb", out, "big")
    raise AssertionError("应该拒绝")
except skins.ImportErrorCN as e:
    assert "5000" in str(e)
print("太大的模型：拒绝")

# ---- 5) .skin 里的 hd 行：Lua 和 Python 都认，路径穿越不认
Skin = L.eval('require("skin")')[0]
sk, warns = Skin.parse("name 测试\nhd 测试模型.spm\nvoxel 2\nv c1 0 0 0\n")
assert sk.hd == "测试模型.spm"
for badname in ("../x.spm", "a/b.spm", "C:x.spm", "x.lua"):
    sk2, w2 = Skin.parse(f"name x\nhd {badname}\nvoxel 2\nv c1 0 0 0\n")
    assert sk2.hd is None and len(w2) == 1, badname
only_hd, _ = Skin.parse("name x\nhd a.spm\n")
assert only_hd is not None and only_hd.hd == "a.spm", "只有高清版也算有效形象"
py = skins.parse("name 测试\nhd 测试模型.spm\n")
assert py.hd == "测试模型.spm" and "hd 测试模型.spm" in skins.dumps(py)
assert skins.parse("hd ../x.spm\n").hd == ""
print("形象文件 hd 行：OK")

# ---- 6) 游戏里：用假的引擎对象跑一遍 build，确认调用顺序和退回逻辑
L2 = new_lua()
res = L2.execute(r'''
local spm = ...
local calls = {}
local function obj(name, extra)
  local o = { name = name, IsValid = function() return true end }
  for k, v in pairs(extra or {}) do o[k] = v end
  return o
end
local tex = obj("tex")
local params = {}
local mid = obj("mid", {
  SetTextureParameterValue = function(self, p, t) params[p] = t end,
  K2_GetTextureParameterValue = function(self, p) return params[p] end,
})
local sections = 0
local comp = obj("pmc", {
  SetCollisionEnabled = function() end, SetCastShadow = function() end,
  CreateMeshSection_LinearColor = function(self, idx, v, t, n, uv) calls[#calls+1] = "mesh" .. idx .. ":" .. #v .. ":" .. #t; sections = sections + 1 end,
  CreateDynamicMaterialInstance = function(self, i, parent) calls[#calls+1] = "mat:" .. parent.name; return mid end,
  GetNumSections = function() return sections end,
  K2_DestroyComponent = function() calls[#calls+1] = "destroy" end,
})
local rl = obj("rl", { ImportFileAsTexture2D = function(self, w, p) calls[#calls+1] = "tex:" .. p; return tex end })
-- 第一个材质（Paper2D 受光照）这台机器上没有，第二个有
local found = {
  ["/Script/Engine.Default__KismetRenderingLibrary"] = rl,
  ["/Engine/EngineMaterials/Widget3DPassThrough.Widget3DPassThrough"] = obj("/Engine/EngineMaterials/Widget3DPassThrough.Widget3DPassThrough"),
}
StaticFindObject = function(p) return found[p] end
LoadAsset = function(p) return found[p] end
local dir = os.tmpname()
os.remove(dir)
local f = io.open(dir .. "x.spm", "wb"); f:write(spm); f:close()
local HD = require("hdmesh")
local body = { _addComponent = function() return comp end }
local skin = { id = "x", hd = "x.spm", dir = dir }
local c, note, textured = HD.build(body, skin, "world", { HDDoubleSided = true })
local c2, why = HD.build(body, { id = "y", hd = "../x.spm", dir = dir }, "world", {})
local c3, why3 = HD.build(body, { id = "z", hd = "none.spm", dir = dir }, "world", {})
os.remove(dir .. "x.spm")
return c ~= nil, note, textured, table.concat(calls, " "), c2 == nil, why, c3 == nil, why3
''', raw)
ok, note, textured, calls, rej, why, rej3, why3 = res
print("build：", note, "|", calls)
assert ok and textured, note
assert "mesh0:" in calls and "tex:" in calls and "Widget3DPassThrough" in note
assert calls.index("mesh0") < calls.index("tex:")
assert rej and "文件名" in why
assert rej3 and "读不到" in why3


# ---- 7) 导入用的文件名只用英文（游戏里 Lua 在 Windows 上开中文路径可能失败）
assert skins.file_id("fox_v2") == "fox_v2"
fid = skins.file_id("测试模型")
import re as _re  # noqa: E402
assert _re.fullmatch(r"\d{14}_[0-9a-f]{8}", fid), fid
assert skins.file_id("cat 猫").isascii()
print("文件名：", fid)
print("PASS hd model")
