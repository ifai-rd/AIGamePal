"""12-19 站长：嘴有点小，说话时会张嘴吗？v3.7 模型嘴里藏了一片口腔，绑骨加了 mouth_up / mouth_lo 两根挂在头上的骨头。
游戏里说话时按音节一开一合（最多每秒 30 次），不说话合上；张嘴从头发飘荡的名额里让，每帧引擎调用数不变。"""
import math
import pathlib
from lupa import lua54

ROOT = pathlib.Path(__file__).resolve().parents[1]
SCRIPTS = ROOT / "game-mod/ue4ss/Mods/SpiritPal/Scripts"

SETUP = r'''
local M = require("uepet")
package.loaded["pose_velissea"] = nil
local lib = require("pose_velissea")
lib.mouth = lib.mouth or { mouth_lo = { 0, 0.0449, 0, 0.999 }, mouth_up = { 0, -0.0703, 0, 0.9975 } }
SETS, LAST = {}, {}
COMP = {}
function COMP:IsValid() return true end
function COMP:GetBoneIndex(n) return 1 end
function COMP:GetBoneRotationByName(n, sp) return { Pitch = 0, Yaw = 0, Roll = 0 } end
function COMP:SetBoneRotationByName(n, r, sp) SETS[#SETS + 1] = n; LAST[n] = M.rotToQuat(r) end
P = M.loadPoses(COMP, "/Game/Pets/SK_Velissea.SK_Velissea")
pet = { comp = COMP, poses = P }
function run(frames, talking, fpf, t0)
  local per, mouth, mx = {}, 0, 0
  for i = 1, frames do
    SETS = {}
    M.flowStep(pet, P, { t = (t0 or 0) + i / 95, dt = 1 / 95, frame = i, flowPerFrame = fpf or 6, st = { speed = 0 }, talking = talking }, {})
    mx = math.max(mx, #SETS)
    for _, n in ipairs(SETS) do if n:match("^mouth") then mouth = mouth + 1 end end
  end
  return mx, mouth
end
'''


def new_lua():
    L = lua54.LuaRuntime(unpack_returned_tuples=True)
    L.execute(f'package.path = [[{SCRIPTS.as_posix()}/?.lua;]] .. package.path; FName = function(s) return s end')
    L.execute(SETUP)
    return L


def test_talking_opens_and_closes_mouth_within_budget():
    L = new_lua()
    assert L.eval("#P.mouth") == 2
    mx, mouth = L.eval("run(190, true, 6)")   # 2 秒，95 帧/秒
    assert mx <= 6, mx
    assert 40 <= mouth <= 2 * 30 * 2 + 2, mouth   # 每秒最多 30 次、每次两根
    mx, mouth = L.eval("run(95, false, 6, 10)")
    assert mouth == 2, "不说话：合上一次（两根），之后不再设"
    assert L.eval("P.mouthLv") == 0


def test_mouth_needs_a_slot_even_when_flow_is_off():
    L = new_lua()
    mx, mouth = L.eval("run(95, true, 1)")
    assert mx <= 1 and mouth > 20


def test_level_range_and_closed_when_silent():
    L = new_lua()
    lv = [L.eval(f"require('uepet').mouthLevel({{ talking = true, t = {i / 100} }})") for i in range(400)]
    assert min(lv) == 0 and max(lv) > 0.8
    assert sum(1 for v in lv if v > 0) > 250, "说话时大多数时间张着（音节之间偶尔合上）"
    assert L.eval("require('uepet').mouthLevel({ talking = false, t = 1 })") == 0
    assert L.eval("require('uepet').mouthLevel({ talking = true, t = 1, mouth = false })") == 0


def test_mouth_follows_head():
    L = new_lua()
    L.execute("pet.headQ = { X = 0, Y = 0, Z = math.sin(math.rad(15)), W = math.cos(math.rad(15)) }")
    L.eval("run(20, false, 6)")   # 合着：正好等于头的转角 × 静止朝向
    L.execute("P.mouthLv = 0.5; P.mouthQ = nil")
    L.eval("run(3, false, 6)")
    q = L.eval("LAST.mouth_lo")
    h = L.eval("pet.headQ")
    d = abs(q.X * h.X + q.Y * h.Y + q.Z * h.Z + q.W * h.W)
    assert 2 * math.degrees(math.acos(min(1, d))) < 0.5


def test_rig_adds_mouth_bones_and_exports_open_angles():
    rig = (ROOT / "tools/ue_pet/rig_humanoid.py").read_text(encoding="utf-8")
    girl = rig[rig.index("def rig_girl"):]
    girl = girl[:girl.index("\ndef ", 10)]
    assert "find_mouth(obj)" in girl and "skin_mouth(obj)" in girl
    assert "mouth_open_quats(rig)" in rig and "MOUTH_UV" in rig and '"    mouth = {"' in rig
