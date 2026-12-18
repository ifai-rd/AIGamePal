"""把 GPT-SoVITS 声音包“搬”到 Kokoro 上（Kokoro 能在英特尔 NPU 上念，GPT-SoVITS 不能）。

Kokoro 不能直接克隆声音：它的每个音色是一组数字（voices/zf_xxx.pt）。这里拿声音包的参考录音当样本，
1. 用说话人识别模型（CAM++，FunASR 自带）听出这段录音“是谁的声音”，得到一个声纹；
2. 用 Kokoro 自带的一百多个中文音色各念一句，比一比哪个声纹最接近；
3. 把最像的几个按相似度混合，再在附近一点点随机微调，留下更像的（思路同开源项目 KVoiceWalk）。
结果是音色接近原声，不会一模一样（语气、口癖学不来）。存到 my_voices/kokoro/像<名字>.pt，
设置页的 Kokoro 音色里就能选；旁边有一段 .wav 试听。

运行：python -m spiritpal --kokoro-match [声音id,…]（不写 = 全部声音包），全在 CPU 上，每个声音几分钟。
"""
from __future__ import annotations

import json
import logging
import time
from pathlib import Path

import numpy as np

from .config import APP_DIR

log = logging.getLogger("spiritpal.voice_match")

OUT_DIR = "my_voices/kokoro"
PREFIX = "像"
# 试念的句子：有长有短、有问有答，声纹比较稳
SAMPLE_TEXT = "今天风有点大，我们先去前面的山洞里躲一躲吧。这个首领出招很快，别贪刀，看准了再闪！"
PREVIEW_TEXT = "主人，我准备好了。这次的首领交给我盯着，你放心往前冲吧！"


def out_dir() -> Path:
    return APP_DIR / OUT_DIR


def custom_voices() -> list[str]:
    """已经做好的仿声音色（设置页下拉框里列在最前面）。"""
    d = out_dir()
    return sorted(p.stem for p in d.glob(f"{PREFIX}*.pt")) if d.is_dir() else []


def custom_voice_path(name: str) -> Path | None:
    p = out_dir() / f"{name}.pt"
    return p if name and p.exists() else None


def cosine(a: np.ndarray, b: np.ndarray) -> float:
    a, b = np.asarray(a, dtype=np.float64).ravel(), np.asarray(b, dtype=np.float64).ravel()
    return float(a @ b / (np.linalg.norm(a) * np.linalg.norm(b) + 1e-9))


def to16k(audio: np.ndarray, rate: int) -> np.ndarray:
    audio = np.asarray(audio, dtype=np.float32).ravel()
    if rate == 16000:
        return audio
    from math import gcd

    from scipy.signal import resample_poly

    g = gcd(rate, 16000)
    return resample_poly(audio, 16000 // g, rate // g).astype(np.float32)


class Embedder:
    """说话人声纹：FunASR 的 CAM++（中文说话人识别，第一次会从 ModelScope 下载约 30MB）。"""

    def __init__(self):
        from funasr import AutoModel

        self.model = AutoModel(model="cam++", device="cpu", disable_update=True, disable_pbar=True, log_level="ERROR")

    def __call__(self, audio16k: np.ndarray) -> np.ndarray:
        res = self.model.generate(input=np.asarray(audio16k, dtype=np.float32))
        emb = res[0]["spk_embedding"]
        emb = emb.cpu().numpy() if hasattr(emb, "cpu") else np.asarray(emb)
        emb = emb.ravel().astype(np.float32)
        return emb / (np.linalg.norm(emb) + 1e-9)


class KokoroSampler:
    """用 Kokoro（CPU）拿任意一组音色数字念句子。"""

    def __init__(self):
        import torch
        from kokoro import KModel, KPipeline

        from .tts import KOKORO_REPO, kokoro_local_dir

        self.torch = torch
        snap = kokoro_local_dir(KOKORO_REPO)
        if not snap:
            raise RuntimeError("本机还没有 Kokoro 中文模型：先在设置里把语音换成 Kokoro 用一次（会自动下载），再来做")
        pth = sorted(snap.glob("*.pth"))[0]
        self.model = KModel(repo_id=KOKORO_REPO, config=str(snap / "config.json"), model=str(pth)).to("cpu").eval()
        self.voices = {p.stem: torch.load(p, weights_only=True).float()
                       for p in sorted((snap / "voices").glob("z[fm]_*.pt"))}
        if not self.voices:
            raise RuntimeError(f"{snap / 'voices'} 里没有中文音色")
        # 先把句子变成音素，之后反复念不用再转
        self.g2p = KPipeline(lang_code="z", repo_id=KOKORO_REPO, model=False)
        self.phonemes = self.phonemize(SAMPLE_TEXT)

    def say(self, pack, phonemes: list[str] | None = None) -> np.ndarray:
        torch = self.torch
        pack = torch.as_tensor(pack, dtype=torch.float32)
        parts = []
        with torch.no_grad():
            for ps in phonemes or self.phonemes:
                ref = pack[min(len(ps), len(pack)) - 1]
                out = self.model(ps, ref, 1.0)
                audio = getattr(out, "audio", out)
                parts.append(audio.cpu().numpy() if hasattr(audio, "cpu") else np.asarray(audio))
        return np.concatenate(parts).astype(np.float32) if parts else np.zeros(0, dtype=np.float32)

    def phonemize(self, text: str) -> list[str]:
        return [r.phonemes for r in self.g2p(text) if r.phonemes]


def search(target: np.ndarray, voices: dict[str, np.ndarray], score, iters: int = 120, top: int = 5,
           seed: int = 0, say=print, base_scores: dict[str, float] | None = None) -> dict:
    """找最像 target 的音色数字。score(pack) → 声纹相似度（越大越像）。
    返回 {"pack", "score", "nearest", "nearest_score", "ranking", "blend"}。base_scores 可以复用（几个目标共用一次念全部音色）。"""
    names = list(voices)
    scores = dict(base_scores or {})
    for i, n in enumerate(names):
        if n not in scores:
            scores[n] = score(voices[n])
            if (i + 1) % 20 == 0:
                say(f"  试过 {i + 1}/{len(names)} 个自带音色…")
    ranking = sorted(names, key=lambda n: -scores[n])
    best_name = ranking[0]
    best, best_s = np.asarray(voices[best_name], dtype=np.float32), scores[best_name]
    # 混合：最像的几个按相似度加权（相似度差一点权重差很多）
    k = ranking[:max(1, top)]
    w = np.exp((np.array([scores[n] for n in k]) - scores[best_name]) / 0.02)
    w = w / w.sum()
    blend = sum(wi * np.asarray(voices[n], dtype=np.float32) for wi, n in zip(w, k))
    blend_s = score(blend)
    if blend_s > best_s:
        best, best_s = blend.astype(np.float32), blend_s
    # 随机微调：在当前最好的附近加一点噪声（按各音色之间的差异大小），更像就留下，步子越走越小
    stack = np.stack([np.asarray(voices[n], dtype=np.float32) for n in names])
    spread = stack.std(axis=0) + 1e-6
    rng = np.random.default_rng(seed)
    step = 0.25
    for it in range(iters):
        cand = best + rng.standard_normal(best.shape).astype(np.float32) * spread * step
        s = score(cand)
        if s > best_s:
            best, best_s = cand, s
        else:
            step = max(0.03, step * 0.985)
        if (it + 1) % 30 == 0:
            say(f"  微调 {it + 1}/{iters}：相似度 {best_s:.3f}")
    return {"pack": best, "score": best_s, "nearest": best_name, "nearest_score": scores[best_name],
            "ranking": [(n, round(scores[n], 4)) for n in ranking[:10]], "blend": round(blend_s, 4), "base_scores": scores}


def _read_wav(path: str) -> tuple[np.ndarray, int]:
    import soundfile as sf

    audio, rate = sf.read(path, dtype="float32", always_2d=True)
    return audio.mean(axis=1), rate


def cmd_match(ids: str = "", iters: int = 120) -> int:
    """命令行入口：给每个 GPT-SoVITS 声音做一个最像的 Kokoro 音色。"""
    import soundfile as sf

    from .gsv_voices import load_voices, voices_folder

    voices = [v for v in load_voices(voices_folder()) if v.get("ref_audio") and Path(v["ref_audio"]).exists()]
    want = [x.strip() for x in (ids or "").split(",") if x.strip()]
    if want:
        voices = [v for v in voices if v["id"] in want or v["name"] in want]
    if not voices:
        print(f"没找到声音包（{voices_folder()} 下的 voices.json，参考录音要在）")
        return 1
    print(f"要做 {len(voices)} 个：{'、'.join(v['name'] for v in voices)}。全在 CPU 上，每个几分钟。")
    t0 = time.time()
    emb = Embedder()
    kk = KokoroSampler()
    print(f"Kokoro 自带 {len(kk.voices)} 个中文音色，先挨个念一句听声纹（只做一次）…")
    base_embs = {n: emb(to16k(kk.say(p), 24000)) for n, p in kk.voices.items()}
    d = out_dir()
    d.mkdir(parents=True, exist_ok=True)
    preview_ps = kk.phonemize(PREVIEW_TEXT)
    report = {}
    for v in voices:
        audio, rate = _read_wav(v["ref_audio"])
        target = emb(to16k(audio, rate))
        print(f"\n{v['name']}：参考录音 {len(audio) / rate:.1f} 秒")
        res = search(target, {n: p.numpy() for n, p in kk.voices.items()},
                     lambda pack: cosine(target, emb(to16k(kk.say(pack), 24000))), iters=iters,
                     base_scores={n: cosine(target, e) for n, e in base_embs.items()})
        name = f"{PREFIX}{v['name']}"
        kk.torch.save(kk.torch.from_numpy(np.ascontiguousarray(res["pack"])), d / f"{name}.pt")
        sf.write(d / f"{name}.wav", kk.say(res["pack"], preview_ps), 24000)
        sf.write(d / f"{name}-最接近的自带音色{res['nearest']}.wav", kk.say(kk.voices[res["nearest"]], preview_ps), 24000)
        report[name] = {"source": v["id"], "score": round(res["score"], 4), "nearest": res["nearest"],
                        "nearest_score": round(res["nearest_score"], 4), "blend": res["blend"], "top10": res["ranking"]}
        print(f"[✓] {name}：相似度 {res['score']:.3f}（最接近的自带音色 {res['nearest']} 是 {res['nearest_score']:.3f}）")
    (d / "match_report.json").write_text(json.dumps(report, ensure_ascii=False, indent=1), encoding="utf-8")
    print(f"\n做好了，用时 {(time.time() - t0) / 60:.0f} 分钟。试听：{d}\\像*.wav")
    print("用法：设置 → 声音 → 语音选 Kokoro，音色选“像…”。想在 NPU 上念，再打开 NPU 加速里的“语音合成用 NPU”。")
    return 0
