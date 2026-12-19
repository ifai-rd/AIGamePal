"""设置页面保存不冲掉别人改的设置（12-19 实机：设置页面开了几个小时，期间实测改过的模型、头发参数、肤色，
在页面点保存时被整份覆盖）。保存时只写页面里真改了的键，其余保留文件里现在的值，页面不认识的键也保留。"""
import pathlib
import sys
import tempfile

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1] / "companion"))

from spiritpal import settings_store as ss  # noqa: E402


def _store(text):
    rd = pathlib.Path(tempfile.mkdtemp()) / "runtime"
    rd.mkdir()
    st = ss.SettingsStore.__new__(ss.SettingsStore)
    st.runtime_dir = lambda: rd
    (rd / "settings.txt").write_text(text, encoding="utf-8")
    return st, rd / "settings.txt"


def _read(p):
    return dict(l.split("\t", 1) for l in p.read_text(encoding="utf-8").splitlines() if "\t" in l)


def test_save_keeps_keys_changed_elsewhere_meanwhile():
    st, p = _store("PetScale\t1.65\nHumanFlowAmp\t1.6\n")
    vals = st.load_game()                       # 页面打开，读到这时候的样子
    # 页面开着的时候，实测把文件改了：换模型、调头发、调肤色、删掉一项
    p.write_text("PetScale\t1.65\nPetAsset\t/Game/Pets/SK_Velissea.SK_Velissea\nHumanBangAmp\t3\n"
                 "PetMatVectors\tAlbedo_Controls@Skin=1.3,0.74,0.9,0\n", encoding="utf-8")
    vals["ShowBubble"] = False                  # 页面里只改了一项
    st.save_game(vals)
    got = _read(p)
    assert got["ShowBubble"] == "0"
    assert got["PetAsset"] == "/Game/Pets/SK_Velissea.SK_Velissea"
    assert got["HumanBangAmp"] == "3" and got["PetMatVectors"] == "Albedo_Controls@Skin=1.3,0.74,0.9,0"
    assert got["PetScale"] == "1.65", "页面没改的键保留文件里现在的值"


def test_save_writes_what_the_page_changed():
    st, p = _store("PetScale\t1.65\n")
    vals = st.load_game()
    p.write_text("PetScale\t1.2\n", encoding="utf-8")
    vals["PetScale"] = 1.0                      # 页面里把大小拖成 1
    st.save_game(vals)
    assert float(_read(p)["PetScale"]) == 1.0
    # 再存一次（没再改）：保留文件里现在的值
    p.write_text("PetScale\t1.4\n", encoding="utf-8")
    st.save_game(vals)
    assert float(_read(p)["PetScale"]) == 1.4
