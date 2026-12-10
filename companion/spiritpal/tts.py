"""本地语音合成。统一接口：synth(text) -> (float32 单声道数组, 采样率)。"""
from __future__ import annotations

import io
import logging
import re
import tempfile
import wave
from pathlib import Path

import numpy as np

log = logging.getLogger("spiritpal.tts")


def _wav_bytes_to_np(data: bytes) -> tuple[np.ndarray, int]:
    with wave.open(io.BytesIO(data)) as w:
        rate, ch, width = w.getframerate(), w.getnchannels(), w.getsampwidth()
        raw = w.readframes(w.getnframes())
    if width == 2:
        a = np.frombuffer(raw, dtype=np.int16).astype(np.float32) / 32768
    elif width == 4:
        a = np.frombuffer(raw, dtype=np.int32).astype(np.float32) / 2147483648
    else:
        a = (np.frombuffer(raw, dtype=np.uint8).astype(np.float32) - 128) / 128
    if ch > 1:
        a = a.reshape(-1, ch).mean(axis=1)
    return a, rate


def clean_for_speech(text: str) -> str:
    """去掉 TTS 念不好的东西：表情、markdown、括号里的动作描写。"""
    text = re.sub(r"[（(][^）)]{0,20}[）)]", "", text)      # （叉腰）这类动作
    text = re.sub(r"[*_`#>~\[\]]", "", text)
    text = re.sub(r"[\U0001F000-\U0001FAFF☀-➿]", "", text)  # emoji
    text = text.replace("…", "，").replace("~", "").replace("～", "")
    return text.strip()


class TTS:
    rate = 24000

    def synth(self, text: str) -> tuple[np.ndarray, int]:
        raise NotImplementedError


class NoTTS(TTS):
    def synth(self, text):
        return np.zeros(0, dtype=np.float32), 24000


def kokoro_local_dir(repo: str):
    """本机 HuggingFace 缓存里的 Kokoro 快照目录（有 config.json 和 .pth 才算）。"""
    import os

    roots = [Path(os.environ["HF_HOME"]) / "hub"] if os.environ.get("HF_HOME") else []
    roots.append(Path.home() / ".cache" / "huggingface" / "hub")
    for r in roots:
        for snap in sorted((r / f"models--{repo.replace('/', '--')}" / "snapshots").glob("*")):
            if (snap / "config.json").exists() and list(snap.glob("*.pth")):
                return snap
    return None


class KokoroTTS(TTS):
    def __init__(self, cfg: dict, voice: dict):
        from kokoro import KModel, KPipeline

        repo = cfg.get("repo_id", "hexgrad/Kokoro-82M-v1.1-zh")
        device = cfg.get("device", "cpu")
        if device == "auto":
            try:
                import torch

                device = "cuda" if torch.cuda.is_available() else "cpu"
            except Exception:
                device = "cpu"
        log.info("加载 Kokoro 语音模型 %s（%s）…首次会自动下载", repo, device)
        # 实测（2026-12-10，国内网络）：传 repo_id 时，加载模型和每个音色第一次用都会先联网查更新，
        # 连不上要干等约 10 秒。本机缓存里有就直接用本地文件。
        self.local = kokoro_local_dir(repo)
        if self.local:
            pth = sorted(self.local.glob("*.pth"))[0]
            self.model = KModel(repo_id=repo, config=str(self.local / "config.json"), model=str(pth)).to(device).eval()
        else:
            self.model = KModel(repo_id=repo).to(device).eval()
        en = KPipeline(lang_code="a", repo_id=repo, model=False)

        def en_callable(t):
            try:
                return next(en(t)).phonemes
            except Exception:
                return t

        self.pipe = KPipeline(lang_code="z", repo_id=repo, model=self.model, en_callable=en_callable)
        self.voice = voice.get("kokoro_voice", "zf_001")
        self.speed = float(voice.get("speed", 1.1))
        import threading

        self.lock = threading.RLock()   # 设置页面试听时会临时换音色，和正常说话错开

    def synth(self, text):
        with self.lock:
            return self._synth(text)

    def _synth(self, text):
        base = self.speed

        def speed(len_ps):  # 长句放慢一点，防止赶
            s = 1.0 if len_ps <= 83 else (1 - (len_ps - 83) / 500 if len_ps < 183 else 0.8)
            return s * base

        voice = self.voice
        if self.local and (self.local / "voices" / f"{voice}.pt").exists():
            voice = str(self.local / "voices" / f"{voice}.pt")
        parts = [r.audio for r in self.pipe(text, voice=voice, speed=speed)]
        if not parts:
            return np.zeros(0, dtype=np.float32), 24000
        audio = np.concatenate([p.cpu().numpy() if hasattr(p, "cpu") else np.asarray(p) for p in parts])
        return audio.astype(np.float32), 24000


class QwenTTS(TTS):
    """Qwen3-TTS CustomVoice（阿里 2026-01 开源，Apache-2.0）。音质明显好于 Kokoro，但要用显卡，
    会和游戏、大模型抢显存，建议 12GB 以上显存且大模型用 4b 时再开。"""

    def __init__(self, cfg: dict, voice: dict):
        import torch
        from qwen_tts import Qwen3TTSModel

        model = cfg.get("model", "Qwen/Qwen3-TTS-12Hz-0.6B-CustomVoice")
        device = cfg.get("device", "cuda:0")
        log.info("加载 Qwen3-TTS %s（%s）…首次会自动下载", model, device)
        self.model = Qwen3TTSModel.from_pretrained(model, device_map=device, dtype=torch.bfloat16)
        self.speaker = voice.get("qwen_speaker", "Vivian")
        self.instruct = voice.get("qwen_instruct", "")

    def synth(self, text):
        kw = dict(text=text, language="Chinese", speaker=self.speaker)
        if self.instruct:
            kw["instruct"] = self.instruct
        try:
            wavs, sr = self.model.generate_custom_voice(**kw)
        except TypeError:  # 0.6B 不支持 instruct
            kw.pop("instruct", None)
            wavs, sr = self.model.generate_custom_voice(**kw)
        a = wavs[0]
        a = a.cpu().numpy() if hasattr(a, "cpu") else np.asarray(a)
        return a.astype(np.float32).reshape(-1), int(sr)


class PiperTTS(TTS):
    def __init__(self, cfg: dict, voice: dict):
        from piper import PiperVoice

        path = cfg.get("model_path") or voice.get("piper_model", "")
        if not path or not Path(path).exists():
            raise FileNotFoundError("Piper 模型路径没填或不存在（tts.piper.model_path）")
        self.voice = PiperVoice.load(path)
        self.length_scale = 1.0 / float(voice.get("speed", 1.1))

    def synth(self, text):
        buf = io.BytesIO()
        with wave.open(buf, "wb") as w:
            try:
                from piper import SynthesisConfig

                self.voice.synthesize_wav(text, w, syn_config=SynthesisConfig(length_scale=self.length_scale))
            except ImportError:  # 旧版 piper-tts
                self.voice.synthesize(text, w, length_scale=self.length_scale)
        return _wav_bytes_to_np(buf.getvalue())


class SapiTTS(TTS):
    """Windows 自带语音，零下载。音色一般，但开箱即用。"""

    def __init__(self, cfg: dict, voice: dict):
        import pyttsx3

        self.engine = pyttsx3.init()
        want = (cfg.get("voice") or "").lower()
        for v in self.engine.getProperty("voices"):
            if want and want in (v.name or "").lower():
                self.engine.setProperty("voice", v.id)
                break
        else:
            for v in self.engine.getProperty("voices"):
                if "zh" in str(getattr(v, "languages", "")).lower() or "chinese" in (v.name or "").lower():
                    self.engine.setProperty("voice", v.id)
                    break
        base = self.engine.getProperty("rate") or 200
        self.engine.setProperty("rate", int(base * (1 + 0.1 * float(cfg.get("rate", 1)))))

    def synth(self, text):
        tmp = Path(tempfile.gettempdir()) / "spiritpal_sapi.wav"
        self.engine.save_to_file(text, str(tmp))
        self.engine.runAndWait()
        return _wav_bytes_to_np(tmp.read_bytes())


class GptSovitsTTS(TTS):
    """调用自己部署的 GPT-SoVITS api_v2（/tts）。请只用你有权使用的声音。"""

    def __init__(self, cfg: dict, voice: dict):
        import httpx

        self.client = httpx.Client(timeout=60)
        self.cfg = cfg
        self.speed = float(voice.get("speed", 1.1))

    def synth(self, text):
        params = {
            "text": text, "text_lang": "zh",
            "ref_audio_path": self.cfg.get("ref_audio_path", ""),
            "prompt_text": self.cfg.get("prompt_text", ""),
            "prompt_lang": self.cfg.get("prompt_lang", "zh"),
            "media_type": "wav", "streaming_mode": False, "speed_factor": self.speed,
        }
        r = self.client.post(self.cfg.get("url", "http://127.0.0.1:9880/tts"), json=params)
        r.raise_for_status()
        return _wav_bytes_to_np(r.content)


ENGINES = {"qwen3tts": QwenTTS, "kokoro": KokoroTTS, "piper": PiperTTS, "sapi": SapiTTS, "gptsovits": GptSovitsTTS, "none": NoTTS}


def build_tts(cfg: dict, voice: dict) -> TTS:
    """按配置建 TTS；失败时依次退回到 sapi → 静音，并打日志说明原因。"""
    engine = cfg.get("engine", "kokoro")
    order = [engine] + [e for e in ("kokoro", "sapi", "none") if e != engine]
    for name in order:
        cls = ENGINES.get(name)
        if not cls:
            continue
        try:
            sub = cfg.get(name, {}) if isinstance(cfg.get(name), dict) else {}
            t = cls(sub, voice) if name != "none" else NoTTS()
            if name != engine:
                log.warning("语音引擎 %s 不可用，已改用 %s", engine, name)
            return t
        except Exception as e:
            log.warning("语音引擎 %s 初始化失败：%s", name, e)
    return NoTTS()
