"""GPT-SoVITS 声音包 → 最像的 Kokoro 音色：搜索逻辑（假声纹）、做好的音色在设置页和语音合成里能用上。"""
import pathlib
import sys
import tempfile

import numpy as np

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1] / "companion"))

from spiritpal import tts, voice_match as vm  # noqa: E402


def test_search_gets_closer():
    """自带音色里没有一模一样的：混合 + 微调之后要比最接近的自带音色更像。"""
    rng = np.random.default_rng(1)
    voices = {f"zf_{i:03d}": rng.standard_normal((8, 1, 4)).astype(np.float32) for i in range(12)}
    target = (0.6 * voices["zf_003"] + 0.4 * voices["zf_007"]).ravel()

    def score(pack):
        return vm.cosine(target, pack)

    res = vm.search(target, voices, score, iters=200, say=lambda *_: None)
    assert res["nearest"] in ("zf_003", "zf_007"), res["ranking"]
    assert res["score"] > res["nearest_score"] + 0.02, (res["score"], res["nearest_score"])
    assert res["pack"].shape == (8, 1, 4) and res["pack"].dtype == np.float32
    # 复用已经算好的自带音色分数：不再重复念
    calls = []
    vm.search(target, voices, lambda p: calls.append(1) or score(p), iters=5, say=lambda *_: None,
              base_scores={n: score(p) for n, p in voices.items()})
    assert len(calls) == 1 + 5, len(calls)   # 只有混合 1 次 + 微调 5 次
    print("PASS search gets closer")


def test_resample_and_cosine():
    a = np.sin(np.arange(24000) / 24000 * 2 * np.pi * 440).astype(np.float32)
    b = vm.to16k(a, 24000)
    assert len(b) == 16000 and b.dtype == np.float32
    assert abs(vm.cosine([1, 0], [1, 0]) - 1) < 1e-6 and abs(vm.cosine([1, 0], [0, 1])) < 1e-6
    print("PASS resample and cosine")


def test_custom_voice_listed_and_used():
    old = vm.APP_DIR
    tmp = pathlib.Path(tempfile.mkdtemp())
    try:
        vm.APP_DIR = tmp
        assert vm.custom_voices() == [] and vm.custom_voice_path("像大小姐") is None
        d = tmp / vm.OUT_DIR
        d.mkdir(parents=True)
        (d / "像大小姐.pt").write_bytes(b"x")
        (d / "像大小姐.wav").write_bytes(b"x")
        assert vm.custom_voices() == ["像大小姐"]
        assert vm.custom_voice_path("像大小姐") == d / "像大小姐.pt"
        names = tts.kokoro_voices()
        assert names[0] == "像大小姐" and "zf_001" in names, names[:3]
    finally:
        vm.APP_DIR = old
    print("PASS custom voice listed and used")


if __name__ == "__main__":
    test_search_gets_closer()
    test_resample_and_cosine()
    test_custom_voice_listed_and_used()
