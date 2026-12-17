"""12-17 站长：人形宠物大小可调，最大 1.2 米。
设置页按厘米换算 PetScale；游戏里变大后自动离远、放低、脚往下放，跑步时不挡在前面路中间，和角色身体也多留距离。"""
import pathlib
import sys

ROOT = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "companion"))
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
from spiritpal.settings_store import pet_height_cm, pet_scale_for_height  # noqa: E402
from test_lua import new_lua  # noqa: E402


def test_height_conversion():
    assert abs(pet_height_cm(1.0, 0.85) - 36.55) < 0.1
    ps = pet_scale_for_height(120, 0.85)
    assert abs(ps - 3.283) < 0.01, ps            # 实机试过 3.3 合适
    assert abs(pet_height_cm(ps, 0.85) - 120) < 0.01
    assert abs(pet_height_cm(pet_scale_for_height(300, 0.85), 0.85) - 120) < 0.01, "最大 1.2 米"


RUN = r'''
local petH, speed = ...
local cfg = require("config")
local F = require("follow")
local f = F.new(cfg)
local yaw = 0
local p = { X = 0, Y = 0, Z = 0 }
local fwdMax, sideSum, n, minD = -1e9, 0, 0, 1e9
for i = 1, 60 * 6 do
  p = { X = p.X + speed / 60, Y = 0, Z = 0 }
  local out = f:step(1/60, { player = p, playerVel = { X = speed, Y = 0, Z = 0 }, camYaw = yaw, camPitch = -10,
      camPos = { X = p.X - 300, Y = 0, Z = 60 }, fps = 60, petH = petH })
  if i > 180 then
    local dx, dy = f.pos.X - p.X, f.pos.Y - p.Y
    fwdMax = math.max(fwdMax, dx)
    sideSum, n = sideSum + dy, n + 1
    minD = math.min(minD, math.sqrt(dx * dx + dy * dy))
  end
end
return fwdMax, sideSum / n, minD, f.pos.Z - p.Z
'''


def run(petH, speed):
    L = new_lua()
    return L.execute(RUN, petH, speed)


def test_follow_scales_with_size():
    small = run(None, 0)
    same = run(36.5, 0)
    big = run(120, 0)
    print(f"站定：默认 横向 {small[1]:.0f} 高 {small[3]:.0f}；1.2 米 横向 {big[1]:.0f} 高 {big[3]:.0f}")
    assert abs(small[1] - same[1]) < 1 and abs(small[3] - same[3]) < 1, "默认大小什么都不变"
    assert big[1] > small[1] + 45, "变大后离远"
    assert big[3] < small[3] - 25, "变大后放低"


def test_big_pet_does_not_lead_on_run():
    small = run(None, 700)
    big = run(120, 700)
    print(f"冲刺：默认 最靠前 {small[0]:.0f}、横向 {small[1]:.0f}；1.2 米 最靠前 {big[0]:.0f}、横向 {big[1]:.0f}、最近 {big[2]:.0f}")
    assert big[0] < small[0] - 20, "大个子跑步时不往前冲"
    assert big[1] > small[1] + 40, "跑步时也在侧面，不在路中间"
    assert big[2] > 90


def test_foot_offset_only_for_bones_pets():
    src = (ROOT / "game-mod/ue4ss/Mods/SpiritPal/Scripts/uepet.lua").read_text(encoding="utf-8")
    assert 'cfg.PetAnimMode == "bones"' in src and "SizeFootK" in src


if __name__ == "__main__":
    test_height_conversion()
    test_follow_scales_with_size()
    test_big_pet_does_not_lead_on_run()
    test_foot_offset_only_for_bones_pets()
    print("ok")
