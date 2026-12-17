"""载入本地 VITS 模型并合成。"""
from __future__ import annotations

import json
import logging
import re
from pathlib import Path

import numpy as np

log = logging.getLogger("spiritpal.vits")

_SPLIT = re.compile(r"(?<=[。！？!?；;…~～\n])")


def model_config(pth: Path) -> Path | None:
    """找模型配套的 config：同名 .json，或者去掉“_167k”这类步数后缀的 .json，或者同目录唯一的 config.json。"""
    pth = Path(pth)
    for cand in (pth.with_suffix(".json"), pth.with_name(re.sub(r"_\d+k?$", "", pth.stem) + ".json"),
                 pth.with_name("config.json")):
        if cand.is_file():
            return cand
    return None


def find_models(folder: Path) -> list[Path]:
    """列出文件夹里能用的模型（.pth 且找得到 config），按名字排序。"""
    folder = Path(folder)
    if not folder.is_dir():
        return []
    return sorted(p for p in folder.glob("*.pth") if model_config(p))


def _fold_weight_norm(state: dict) -> dict:
    """把 weight_g / weight_v 折成普通 weight（等价于去掉 weight_norm），这样网络里不用再挂 weight_norm。"""
    import torch

    out = {}
    for k, v in state.items():
        if k.endswith(".weight_v"):
            continue
        if k.endswith(".weight_g"):
            base = k[: -len("_g")]
            vv = state[base + "_v"].float()
            norm = vv.flatten(1).norm(dim=1).view(-1, *([1] * (vv.dim() - 1)))
            out[base] = vv * (v.float() / norm)
            continue
        out[k] = v
    return out


def _load_state(pth: Path) -> dict:
    import torch

    ck = torch.load(str(pth), map_location="cpu", weights_only=True)
    state = ck.get("model", ck) if isinstance(ck, dict) else ck
    return {k: v.float() for k, v in _fold_weight_norm(state).items() if not k.startswith("enc_q.")}


def slim_checkpoint(src: Path, dst: Path) -> int:
    """去掉训练用的优化器状态和后验编码器，存成半精度：约 450MB → 约 70MB，听感不变。返回新文件字节数。"""
    import torch

    ck = torch.load(str(src), map_location="cpu", weights_only=True)
    state = ck.get("model", ck)
    slim = {k: (v.half() if v.is_floating_point() else v) for k, v in state.items() if not k.startswith("enc_q.")}
    torch.save({"model": slim, "iteration": ck.get("iteration", 0)}, str(dst))
    return Path(dst).stat().st_size


def fix_symbols(symbols: list[str], n_vocab: int) -> list[str]:
    """训练时的符号表有时比 config 里写的多两个标点（排在“…”后面、注音字母前面）。
    实测 voice_pth 里的 6 个模型都是这样：config 列了 50 个，模型有 52 个；不补上的话所有注音都错两位，
    念出来像外星话。补上两个占位符后语音识别能一字不差地听写回来。"""
    extra = n_vocab - len(symbols)
    if extra == 2 and len(symbols) > 7 and symbols[6] == "…" and symbols[7] == "ㄅ":
        return symbols[:7] + ["\x00", "\x01"] + symbols[7:]
    if extra < 0:
        raise ValueError(f"模型只有 {n_vocab} 个符号，config 里却列了 {len(symbols)} 个，两个文件不是一套")
    return symbols


class VitsVoice:
    """一个 VITS 模型。synth(text) → (float32 音频, 采样率)。"""

    def __init__(self, pth: str | Path, speed: float = 1.0, noise_scale: float = 0.667, noise_scale_w: float = 0.8,
                 threads: int = 0):
        import torch

        from .net import SynthesizerTrn

        self.pth = Path(pth)
        if not self.pth.is_file():
            raise FileNotFoundError(f"找不到声音模型：{self.pth}")
        cfg_path = model_config(self.pth)
        if not cfg_path:
            raise FileNotFoundError(f"{self.pth.name} 旁边没有配套的 .json（训练时的 config）")
        hps = json.loads(cfg_path.read_text(encoding="utf-8"))
        data, model = hps["data"], dict(hps["model"])
        cleaners = data.get("text_cleaners") or ["chinese_cleaners"]
        if cleaners != ["chinese_cleaners"]:
            raise ValueError(f"只支持中文模型（chinese_cleaners），这个是 {cleaners}")
        self.symbols = list(hps["symbols"])
        self.add_blank = bool(data.get("add_blank", True))
        self.rate = int(data["sampling_rate"])
        self.name = (hps.get("speakers") or [self.pth.stem])[0]
        self.length_scale = 1.0 / max(0.5, min(2.0, float(speed or 1.0)))
        self.noise_scale, self.noise_scale_w = noise_scale, noise_scale_w
        if threads:
            torch.set_num_threads(threads)

        state = _load_state(self.pth)
        n_vocab = state["enc_p.emb.weight"].shape[0]  # 实际训练时的符号数（可能比 config 里列的多几个）
        self.symbols = fix_symbols(self.symbols, n_vocab)
        model.pop("n_speakers", None)
        self.net = SynthesizerTrn(n_vocab, data["filter_length"] // 2 + 1,
                                  model.pop("segment_size", 8192) // data["hop_length"],
                                  n_speakers=int(data.get("n_speakers", 0)),
                                  use_sdp=any(k.startswith("dp.flows.") for k in state), **model)
        self.net.eval()
        missing, unexpected = self.net.load_state_dict(state, strict=False)
        if missing:
            raise RuntimeError(f"模型和程序对不上，缺少 {len(missing)} 组参数（例如 {missing[0]}）")
        if unexpected:
            log.info("VITS 模型里有 %d 组用不上的参数，已忽略", len(unexpected))
        log.info("VITS 声音模型已载入：%s（%d Hz）", self.pth.name, self.rate)

    def _one(self, text: str) -> np.ndarray:
        import torch

        from .text import text_to_ids

        ids = text_to_ids(text, self.symbols, self.add_blank)
        if len(ids) < 3:
            return np.zeros(0, dtype=np.float32)
        x = torch.LongTensor(ids).unsqueeze(0)
        x_len = torch.LongTensor([len(ids)])
        audio = self.net.infer(x, x_len, noise_scale=self.noise_scale, noise_scale_w=self.noise_scale_w,
                               length_scale=self.length_scale)
        return audio[0, 0].float().numpy()

    def synth(self, text: str) -> tuple[np.ndarray, int]:
        """长句按句号、问号等切开分别合成再拼起来（一次喂太长容易走调、也更慢）。"""
        gap = np.zeros(int(self.rate * 0.12), dtype=np.float32)
        parts = []
        for seg in (s.strip() for s in _SPLIT.split(text or "")):
            if not seg:
                continue
            a = self._one(seg)
            if len(a):
                parts += [a, gap]
        if not parts:
            return np.zeros(0, dtype=np.float32), self.rate
        return np.concatenate(parts[:-1]).astype(np.float32), self.rate
