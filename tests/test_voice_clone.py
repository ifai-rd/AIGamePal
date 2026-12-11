"""克隆声音（拍了室友做角色，再让他录 10 秒）：整理录音、没同意不用、设置页能存。"""
import os, sys, pathlib, tempfile, importlib.util
import numpy as np
ROOT = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "companion"))
from spiritpal.voice_clone import check, make_reference, read_wav
from spiritpal import tts as ttsmod


def _voice(sec, sr=32000, lead=1.0):
    t = np.arange(int(sec * sr)) / sr
    a = (0.5 * np.sin(2 * np.pi * 220 * t)).astype(np.float32)
    z = np.zeros(int(lead * sr), dtype=np.float32)
    return np.concatenate([z, a, z]), sr


def test_reference():
    d = pathlib.Path(tempfile.mkdtemp())
    a, sr = _voice(6)
    p, secs = make_reference(a, sr, d / "x.wav")
    assert 6 <= secs <= 6.4, secs              # 头尾静音剪掉了
    b, sr2 = read_wav(p)
    assert sr2 == sr and abs(len(b) / sr - secs) < 0.01
    a, sr = _voice(15)
    _, secs = make_reference(a, sr, d / "y.wav")
    assert secs <= 10, secs                    # 太长截到 10 秒以内
    # 两句话中间有 0.5 秒停顿（在 6 秒处）：要切在停顿上，不是硬切在 9.5 秒的半句话上
    s1, _ = _voice(6, lead=0)
    s2, _ = _voice(7, lead=0)
    gap = np.zeros(int(0.5 * sr), dtype=np.float32)
    _, secs = make_reference(np.concatenate([s1, gap, s2]), sr, d / "w.wav")
    assert 5.8 <= secs <= 6.5, secs
    a, sr = _voice(1.5)
    try:
        make_reference(a, sr, d / "z.wav")
        raise AssertionError("太短应该报错")
    except ValueError as e:
        assert "太短" in str(e)
    return p


def test_consent_required():
    p = test_reference()
    v = {"clone_audio": str(p), "clone_text": "大侠，又躺了？", "clone_consent": False}
    assert "同意" in check(v)
    try:
        ttsmod.GptSovitsTTS({}, v)
        raise AssertionError("没同意不该用")
    except RuntimeError as e:
        assert "同意" in str(e)
    v["clone_consent"] = True
    assert check(v) == ""
    t = ttsmod.GptSovitsTTS({}, v)
    assert t.ref.endswith(".wav") and t.prompt == "大侠，又躺了？"
    assert "填上" in check({**v, "clone_text": " "})
    # 克隆时切回底模：会去调 set_gpt_weights / set_sovits_weights
    calls = []

    class C:
        def get(self, url, params=None):
            calls.append((url, params))
            return type("R", (), {"raise_for_status": lambda s: None})()

        def post(self, *a, **k):
            raise RuntimeError("服务没开")
    import httpx
    real = httpx.Client
    httpx.Client = lambda **k: C()
    try:
        t = ttsmod.GptSovitsTTS({"base_gpt_weights": "g.ckpt", "base_sovits_weights": "s.pth"}, v)
        t.warmup()   # 服务没开也不报错
    finally:
        httpx.Client = real
    assert [u.rsplit("/", 1)[1] for u, _ in calls] == ["set_gpt_weights", "set_sovits_weights"], calls


def test_settings_saves_clone():
    if importlib.util.find_spec("PySide6") is None:
        print("SKIP 设置页克隆声音（没装 PySide6）")
        return
    os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
    from PySide6.QtWidgets import QApplication
    from spiritpal import settings_ui as ui
    app = QApplication.instance() or QApplication([])
    w = ui.SettingsWindow()
    w._write_game = lambda: None
    w.store.save_persona_local = lambda *a, **k: None
    w.seg_tts.set_value("gptsovits")
    w._voice_vis()
    assert not w.row_clone.isHidden()
    w.clone_audio = "/tmp/x.wav"
    w.f_clone_text.setText("你好呀")
    w.cb_consent.setChecked(True)
    _, voice = w._voice_cfg()
    assert voice["clone_audio"] == "/tmp/x.wav" and voice["clone_text"] == "你好呀" and voice["clone_consent"] is True
    w.close()


if __name__ == "__main__":
    test_consent_required()
    test_settings_saves_clone()
    print("test_voice_clone OK")
