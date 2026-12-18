"""12-18：每只宠物自己的分档贴图、不受光亮度（config 的 PetLooks），切宠物时自动换，别的宠物不受影响。"""
import pathlib
import sys

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
from test_uepet_poses import new_lua  # noqa: E402


def test_look_applies_only_to_its_pet():
    L = new_lua()
    L.execute(r'''
    CFG2 = { PetAsset = "Velissea", PetUnlitSatSet = "", PetUnlitBrightness = 0.7, PetSaturation = 0.8, PetBrightness = 1,
             PetLooks = { Velissea = { PetUnlitSatSet = "VelisseaS", PetUnlitSatLevels = "50,60,70,80,100", PetUnlitBrightness = 0.75 } } }
    V = P.lookCfg(CFG2)
    CFG2.PetAsset = "Yolumo"
    Y = P.lookCfg(CFG2)
    ''')
    assert L.eval("V.PetUnlitSatSet") == "VelisseaS" and L.eval("V.PetUnlitBrightness") == 0.75
    assert L.eval("V.PetSaturation") == 0.8 and L.eval("V.PetBrightness") == 1, "滑条还是全局的"
    assert L.eval("P.unlitTextureName(V)") == "VelisseaS80"
    assert L.eval("Y.PetUnlitSatSet") == "" and L.eval("Y.PetUnlitBrightness") == 0.7, "别的宠物不受影响"
    L.execute('CFG2.PetAsset = "/Game/AIGamePal/Velissea/SK_Velissea.SK_Velissea"')
    assert L.eval("P.lookCfg(CFG2).PetUnlitSatSet") == "VelisseaS", "写完整路径也认得"


if __name__ == "__main__":
    test_look_applies_only_to_its_pet()
    print("ok")
