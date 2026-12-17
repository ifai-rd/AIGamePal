"""自己的声音模型（VITS）：找模型和配套 config、符号表补两位、权重归一化折算、没选模型退回 Kokoro、
设置页能存；装了 PyTorch 时再用一个迷你模型从载入一路跑到出声。"""
import json
import pathlib
import sys
import tempfile

ROOT = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "companion"))
from spiritpal import tts as ttsmod  # noqa: E402
from spiritpal.vits import find_models, model_config  # noqa: E402
from spiritpal.vits.synth import fix_symbols  # noqa: E402

SYMBOLS = ["_", "，", "。", "！", "？", "—", "…"] + [chr(c) for c in range(0x3105, 0x312A)] + ["ˉ", "ˊ", "ˇ", "ˋ", "˙", " "]
assert len(SYMBOLS) == 50


def test_find_models():
    d = pathlib.Path(tempfile.mkdtemp())
    for n in ("nvwu.pth", "nvwu_139k.pth", "qishi_337k.pth", "lonely.pth"):
        (d / n).write_bytes(b"")
    (d / "nvwu.json").write_text("{}")
    (d / "qishi.json").write_text("{}")
    assert model_config(d / "nvwu.pth") == d / "nvwu.json"
    assert model_config(d / "nvwu_139k.pth") == d / "nvwu.json"     # 去掉步数后缀也能配上
    assert model_config(d / "lonely.pth") is None                    # 没 config 的不列
    assert [p.name for p in find_models(d)] == ["nvwu.pth", "nvwu_139k.pth", "qishi_337k.pth"]
    assert find_models(d / "nope") == []


def test_fix_symbols():
    s = fix_symbols(SYMBOLS, 52)          # voice_pth 里的模型：config 列 50 个，模型 52 个
    assert len(s) == 52 and s[:7] == SYMBOLS[:7] and s[9] == "ㄅ" and s[-1] == " "
    assert fix_symbols(SYMBOLS, 50) == SYMBOLS
    try:
        fix_symbols(SYMBOLS, 40)
        raise AssertionError("符号比 config 少应该报错")
    except ValueError:
        pass


def test_no_model_falls_back():
    try:
        ttsmod.VitsTTS({}, {})
        raise AssertionError("没选模型应该报错，让 build_tts 退回 Kokoro")
    except RuntimeError as e:
        assert "还没选" in str(e)
    assert "vits" in ttsmod.ENGINES
    assert ttsmod.vits_folder({}).parts[-2:] == ("my_voices", "vits")
    assert ttsmod.vits_folder({"folder": "/x/y"}) == pathlib.Path("/x/y")


def test_settings_wiring():
    src = (ROOT / "companion" / "spiritpal" / "settings_ui.py").read_text(encoding="utf-8")
    assert '("vits", "声音模型")' in src
    assert "vits_model=self.cb_vits.currentData()" in src      # 保存时写进角色的 [voice]
    assert 'self._fill_vits(voice.get("vits_model"' in src        # 打开设置页时选回来
    assert 'voice.get("vits_model"))' in src                     # 换模型后试听会重建
    cfg = (ROOT / "companion" / "config.toml").read_text(encoding="utf-8")
    assert "[tts.vits]" in cfg and 'folder = "my_voices/vits"' in cfg


def _torch_tests():
    try:
        import torch
    except ImportError:
        print("没装 PyTorch，跳过迷你模型测试")
        return
    from spiritpal.vits.net import SynthesizerTrn
    from spiritpal.vits.synth import _fold_weight_norm, slim_checkpoint

    # 权重归一化折算：weight = g * v / |v|
    v = torch.randn(6, 4, 3)
    g = torch.rand(6, 1, 1) + 0.5
    w = _fold_weight_norm({"c.weight_g": g, "c.weight_v": v, "c.bias": torch.zeros(6)})
    assert set(w) == {"c.weight", "c.bias"}
    assert torch.allclose(w["c.weight"].flatten(1).norm(dim=1), g.flatten(), atol=1e-5)

    model = dict(inter_channels=16, hidden_channels=16, filter_channels=32, n_heads=2, n_layers=2, kernel_size=3,
                 p_dropout=0.1, resblock="1", resblock_kernel_sizes=[3], resblock_dilation_sizes=[[1, 3, 5]],
                 upsample_rates=[4, 4], upsample_initial_channel=32, upsample_kernel_sizes=[8, 8], gin_channels=8)
    torch.manual_seed(0)
    net = SynthesizerTrn(52, 513, 32, **model)
    state = {k: v for k, v in net.state_dict().items()}
    # 模拟训练存档：声码器第一层是 weight_norm 的 g/v 形式，再带上优化器和后验编码器
    wt = state.pop("dec.ups.0.weight")
    state["dec.ups.0.weight_v"] = wt
    state["dec.ups.0.weight_g"] = wt.flatten(1).norm(dim=1).view(-1, 1, 1)
    state["enc_q.pre.weight"] = torch.zeros(3)
    d = pathlib.Path(tempfile.mkdtemp())
    torch.save({"model": state, "iteration": 7, "optimizer": {"state": {}, "param_groups": []}, "learning_rate": 1e-4},
               d / "mini_10k.pth")
    (d / "mini.json").write_text(json.dumps({
        "data": {"text_cleaners": ["chinese_cleaners"], "sampling_rate": 16000, "filter_length": 1024, "hop_length": 16,
                 "add_blank": True, "n_speakers": 0},
        "model": model, "speakers": ["mini"], "symbols": SYMBOLS}), encoding="utf-8")

    from spiritpal.vits import VitsVoice

    vv = VitsVoice(d / "mini_10k.pth", speed=1.2)
    assert vv.name == "mini" and vv.rate == 16000 and len(vv.symbols) == 52
    assert abs(vv.length_scale - 1 / 1.2) < 1e-6
    x = torch.LongTensor([[0, 9, 0, 40, 0, 46, 0]])
    a = vv.net.infer(x, torch.LongTensor([7]))
    assert a.shape[0] == 1 and a.shape[1] == 1 and a.shape[2] > 0 and torch.isfinite(a).all()

    slim = d / "mini_slim.pth"
    slim_checkpoint(d / "mini_10k.pth", slim)
    ck = torch.load(str(slim), weights_only=True)
    assert set(ck) == {"model", "iteration"} and not any(k.startswith("enc_q.") for k in ck["model"])
    assert ck["model"]["enc_p.emb.weight"].dtype == torch.float16

    try:
        import jieba  # noqa: F401
        import pypinyin  # noqa: F401
        import cn2an  # noqa: F401
    except ImportError:
        print("没装 jieba / pypinyin / cn2an，跳过中文合成测试")
        return
    from spiritpal.vits.text import chinese_cleaners, text_to_ids

    assert chinese_cleaners("打了3个Boss") == "ㄉㄚˇ ㄌㄜ˙ ㄙㄢˉㄍㄜˋ ㄅㄛˉㄕˋ。"
    ids = text_to_ids("你好", vv.symbols)
    assert ids[0] == 0 and ids[1] == vv.symbols.index("ㄋ") and len(ids) == 2 * 7 + 1   # ㄋㄧˇㄏㄠˇ + 句末补的“。”
    t = ttsmod.VitsTTS({"folder": str(d)}, {"vits_model": "mini_10k.pth", "speed": 1.0, "pitch": 2})
    audio, sr = t.synth("你好呀。再见！")
    assert sr == 16000 and len(audio) > 0 and audio.dtype.name == "float32"
    from spiritpal.quick import set_speed_mul

    set_speed_mul(t, 2.0)
    assert abs(t.model.length_scale - t._base_length_scale / 2) < 1e-9   # 快捷菜单改语速对它也有效


test_find_models()
test_fix_symbols()
test_no_model_falls_back()
test_settings_wiring()
_torch_tests()
print("test_vits OK")
