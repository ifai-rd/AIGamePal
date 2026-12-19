"""12-19 站长：刘海、鬓发一动不动。绑骨给每片加了挂在头上的短骨头 bang1…，游戏里每帧轮流设一根：
跟着头现在的转角走（不和脸分开），再叠很小的往前飘动；风大时飘得多一点。"""
import math
import pathlib
from lupa import lua54

SCRIPTS = pathlib.Path(__file__).resolve().parents[1] / "game-mod/ue4ss/Mods/SpiritPal/Scripts"


def new_lua():
    L = lua54.LuaRuntime(unpack_returned_tuples=True)
    L.execute(f'package.path = [[{SCRIPTS.as_posix()}/?.lua;]] .. package.path; FName = function(s) return s end')
    return L


def test_bangs_follow_head_and_sway_a_little():
    L = new_lua()
    res = L.execute(r'''
    local M = require("uepet")
    local SETS, LAST = {}, {}
    local COMP = {}
    function COMP:IsValid() return true end
    function COMP:GetBoneIndex(n) if n:match("^bang") and tonumber(n:sub(5)) > 3 then return -1 end return 1 end
    function COMP:GetBoneRotationByName(n, sp) return { Pitch = 0, Yaw = 0, Roll = 0 } end
    function COMP:SetBoneRotationByName(n, r, sp) SETS[#SETS + 1] = n; LAST[n] = M.rotToQuat(r) end
    local P = M.loadPoses(COMP, "/Game/Pets/SK_Velissea.SK_Velissea")
    local pet = { comp = COMP, poses = P }
    -- 头往左转 30°
    pet.headQ = { X = 0, Y = 0, Z = math.sin(math.rad(15)), W = math.cos(math.rad(15)) }
    local maxOff = 0
    for i = 1, 300 do
      SETS = {}
      M.bangStep(pet, P, { t = i / 60, frame = i })
      assert(#SETS == 1, "每帧只设一根")
      local q = LAST.bang1
      if q then
        local d = math.abs(q.X * pet.headQ.X + q.Y * pet.headQ.Y + q.Z * pet.headQ.Z + q.W * pet.headQ.W)
        maxOff = math.max(maxOff, 2 * math.deg(math.acos(math.min(1, d))))
      end
    end
    return #P.bangs, maxOff
    ''')
    n, off = res
    assert n == 3
    assert 0.5 < off < 8, f"跟着头转、自己只小幅飘：最大偏离头 {off:.1f}°"


def test_no_bangs_no_calls():
    L = new_lua()
    n = L.execute(r'''
    local M = require("uepet")
    return M.bangStep({ comp = {} }, { bangs = {}, rest = {} }, { t = 0 })
    ''')
    assert n == 0


def test_rig_finds_bangs_by_tip():
    root = pathlib.Path(__file__).resolve().parents[1]
    rig = (root / "tools/ue_pet/rig_humanoid.py").read_text(encoding="utf-8")
    assert "def find_bangs" in rig and "def skin_bangs" in rig and "BANG_TIPS" in rig


def test_bangs_share_flow_budget():
    """刘海按根数和头发分名额：每帧总调用数不变，刘海每根刷新得和头发一样勤（12-19 站长：刘海飘得卡）"""
    L = new_lua()
    res = L.execute(r'''
    local M = require("uepet")
    local SETS = {}
    local COMP = {}
    function COMP:IsValid() return true end
    function COMP:GetBoneIndex(n) return 1 end
    function COMP:GetBoneRotationByName(n, sp) return { Pitch = 0, Yaw = 0, Roll = 0 } end
    function COMP:SetBoneRotationByName(n, r, sp) SETS[#SETS + 1] = n end
    local P = M.loadPoses(COMP, "/Game/Pets/SK_Velissea.SK_Velissea")
    local pet = { comp = COMP, poses = P }
    local per, bangs, last, gap, hair = {}, 0, {}, 0, 0
    for i = 1, 120 do
      SETS = {}
      M.flowStep(pet, P, { t = i / 60, dt = 1 / 60, frame = i, flowPerFrame = 6, st = { speed = 0 } }, {})
      per[#per + 1] = #SETS
      for _, n in ipairs(SETS) do
        if n:match("^bang") then bangs = bangs + 1 else hair = hair + 1 end
        if i > 20 and last[n] then gap = math.max(gap, i - last[n]) end
        last[n] = i
      end
    end
    local mx = 0
    for _, v in ipairs(per) do mx = math.max(mx, v) end
    return mx, bangs, gap, #P.bangs, #P.flow, hair
    ''')
    mx, bangs, gap, nb, nf, hair = res
    assert mx == 6, mx
    assert nb > 0
    # 每根骨头（刘海或头发）大约每 (nb+nf)/6 帧刷新一次
    assert abs(bangs / nb - hair / nf) <= 1.5, (bangs, nb, hair, nf)
    assert gap <= -(-(nb + nf) // 6) + 1, gap


def test_bang_and_neck_weights_applied_in_girl_rig():
    """刘海权重、脖子过渡要在人形（rig_girl）里做，不是小动物那条路"""
    root = pathlib.Path(__file__).resolve().parents[1]
    rig = (root / "tools/ue_pet/rig_humanoid.py").read_text(encoding="utf-8")
    girl = rig[rig.index("def rig_girl"):]
    girl = girl[:girl.index("\ndef ", 10)]
    assert "skin_bangs(obj)" in girl and "skin_neck_top(" in girl
