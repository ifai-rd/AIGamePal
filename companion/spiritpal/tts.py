"""本地语音合成。统一接口：synth(text) -> (float32 单声道数组, 采样率)。"""
from __future__ import annotations

import io
import logging
import os
import re
import tempfile
import time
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
    # 中文语音模型见了英文单词会一个字母一个字母念（站长实测：Boss 念成 B-O-S-S）。只改念的，字幕照旧
    for pat, say in SPOKEN_WORDS:
        text = pat.sub(say, text)
    return text.strip()


# 念的时候换成中文读法（不区分大小写，前后不是英文字母才换）
SPOKEN_WORDS = [(re.compile(rf"(?<![A-Za-z]){w}(?![A-Za-z])", re.I), say) for w, say in (
    ("boss", "波斯"), ("hp", "血量"), ("buff", "增益"), ("debuff", "减益"), ("ok", "欧克"), ("npc", "路人"),
)]


def pitch_shift(audio: np.ndarray, semitones: float) -> np.ndarray:
    """简单变调：重采样让声音整体变尖（连共振峰一起，听起来更“小”、更像卡通角色），时长会一起变短。
    调用方先把语速放慢同样倍数，时长就抵消了。几毫秒的事，不占显卡。"""
    if not semitones or audio.size < 2:
        return audio
    f = 2 ** (semitones / 12)
    n = max(2, int(round(audio.size / f)))
    return np.interp(np.linspace(0, audio.size - 1, n), np.arange(audio.size), audio).astype(np.float32)


class TTS:
    rate = 24000

    def voice_label(self) -> str:
        """这一句用的是哪个声音（打印在终端和日志里，方便确认换声音生效了没有）。"""
        return getattr(self, "_last_label", None) or getattr(self, "label", None) or type(self).__name__

    def synth(self, text: str) -> tuple[np.ndarray, int]:
        raise NotImplementedError


class NoTTS(TTS):
    def synth(self, text):
        return np.zeros(0, dtype=np.float32), 24000


# Kokoro-82M-v1.1-zh 自带的中文女声（zf_）。编号和男声（zm_）交错，并不连续：
# 比如没有 zf_020（那是 zm_020）。填了不存在的音色，程序会去联网下载然后卡住。
KOKORO_ZH_FEMALE = [
    "zf_001", "zf_002", "zf_003", "zf_004", "zf_005", "zf_006", "zf_007", "zf_008", "zf_017", "zf_018",
    "zf_019", "zf_021", "zf_022", "zf_023", "zf_024", "zf_026", "zf_027", "zf_028", "zf_032", "zf_036",
    "zf_038", "zf_039", "zf_040", "zf_042", "zf_043", "zf_044", "zf_046", "zf_047", "zf_048", "zf_049",
    "zf_051", "zf_059", "zf_060", "zf_067", "zf_070", "zf_071", "zf_072", "zf_073", "zf_074", "zf_075",
    "zf_076", "zf_077", "zf_078", "zf_079", "zf_083", "zf_084", "zf_085", "zf_086", "zf_087", "zf_088",
    "zf_090", "zf_092", "zf_093", "zf_094", "zf_099",
]
KOKORO_REPO = "hexgrad/Kokoro-82M-v1.1-zh"


def kokoro_local_dir(repo: str = KOKORO_REPO) -> Path | None:
    """本机 HuggingFace 缓存里的 Kokoro 快照目录（有 config.json 和 .pth 才算）。"""
    roots = [Path(os.environ["HF_HOME"]) / "hub"] if os.environ.get("HF_HOME") else []
    roots.append(Path.home() / ".cache" / "huggingface" / "hub")
    for r in roots:
        for snap in sorted((r / f"models--{repo.replace('/', '--')}" / "snapshots").glob("*")):
            if (snap / "config.json").exists() and list(snap.glob("*.pth")):
                return snap
    return None


def kokoro_voices(repo: str = KOKORO_REPO) -> list[str]:
    """可选的女声：本机已下载就列本机有的，否则列官方清单。"""
    from .voice_match import custom_voices

    mine = custom_voices()   # 从 GPT-SoVITS 声音包仿出来的（像大小姐…），排最前
    snap = kokoro_local_dir(repo)
    if snap:
        local = sorted(p.stem for p in (snap / "voices").glob("zf_*.pt"))
        if local:
            return mine + local
    return mine + list(KOKORO_ZH_FEMALE)


class KokoroOV:
    """Kokoro 跑在 OpenVINO 上（NPU 优先）。只管“音素 → 声音”这一步；把中文变成音素还是 kokoro 包在 CPU 上做（很轻）。

    做法照抄 OpenVINO GenAI 官方的 Kokoro NPU 实现（kokoro_tts_model.cpp）：NPU 只认固定形状，
    所以输入一律补到 512 个音素（用 16 号补），念完按模型自己预测的每个音素时长，把补出来的那段声音剪掉。"""

    PAD_ID = 16
    STYLE_DIM = 256

    def __init__(self, model_dir: Path, device: str = "NPU"):
        import json
        import threading

        from .npu import compile_props   # 先导入：它会关掉 OpenVINO 的使用统计

        import openvino as ov

        cfg = json.loads((model_dir / "config.json").read_text(encoding="utf-8"))
        self.vocab = cfg.get("vocab") or {}
        self.ctx = int((cfg.get("plbert") or {}).get("max_position_embeddings", 512))
        core = ov.Core()
        model = core.read_model(str(model_dir / "openvino_model.xml"))
        self.names = [i.get_any_name() for i in model.inputs]
        self.static = device.startswith("NPU")
        if self.static:
            model.reshape({self.names[0]: [1, self.ctx], self.names[1]: [1, self.STYLE_DIM], self.names[2]: [1]})
            props = compile_props({"NPU_USE_NPUW": "YES", "NPUW_DEVICES": "NPU,CPU", "NPUW_KOKORO": "YES"})
            props["NPUW_CACHE_DIR"] = props.pop("CACHE_DIR")
        else:
            props = compile_props()
        self.compiled = core.compile_model(model, device, props)
        self.has_dur = len(self.compiled.outputs) > 1
        self.req = self.compiled.create_infer_request()
        self.lock = threading.Lock()
        self.device = device

    def ids(self, ps: str) -> list[int]:
        ids = [self.vocab[c] for c in ps if c in self.vocab][: self.ctx - 2]
        return [0, *ids, 0]

    def infer(self, ps: str, ref_s, speed: float) -> np.ndarray:
        ids = self.ids(ps)
        n = len(ids)
        if self.static:
            arr = np.full((1, self.ctx), self.PAD_ID, dtype=np.int64)
            arr[0, :n] = ids
        else:
            arr = np.asarray([ids], dtype=np.int64)
        ref = np.asarray(ref_s, dtype=np.float32).reshape(1, -1)
        with self.lock:
            self.req.infer({self.names[0]: arr, self.names[1]: ref, self.names[2]: np.array([speed], dtype=np.float32)})
            wave = np.array(self.req.get_output_tensor(0).data, dtype=np.float32).reshape(-1)
            dur = np.array(self.req.get_output_tensor(1).data).reshape(-1) if self.has_dur else None
        if self.static and dur is not None and n < dur.size:
            total = float(dur.sum())
            if total > 0:
                wave = wave[: int(wave.size * float(dur[:n].sum()) / total)]
        return wave


class KokoroTTS(TTS):
    def __init__(self, cfg: dict, voice: dict):
        from kokoro import KModel, KPipeline

        repo = cfg.get("repo_id", KOKORO_REPO)
        device = cfg.get("device", "cpu")
        self.ov = None
        if device == "npu":   # 设置页“语音合成用 NPU”：用不了就退回 CPU，照样能说话
            try:
                self.ov = _load_kokoro_ov(cfg)
                log.info("Kokoro 语音合成跑在 %s 上", self.ov.device)
            except Exception as e:  # noqa: BLE001
                log.warning("语音合成用不了 NPU（%s），改用 CPU", e)
            device = "cpu"
        if device == "auto":
            try:
                import torch

                device = "cuda" if torch.cuda.is_available() else "cpu"
            except Exception:
                device = "cpu"
        # 实测（2026-12-10，国内网络）：只传 repo_id 时，加载模型和每个音色第一次用都会先联网查更新，
        # 连不上要干等约 10 秒（启动 29 秒 → 改后 7 秒，试听第一句 10.7 秒 → 0.4~0.8 秒）。
        # 本机缓存里已经有，就直接用本地文件。
        self.local = kokoro_local_dir(repo)
        if self.ov is not None:
            self.model = None   # NPU 上跑，不用再把 PyTorch 版模型装进内存
        elif self.local:
            pth = sorted(self.local.glob("*.pth"))[0]
            log.info("加载 Kokoro 语音模型（本地 %s，%s）", self.local, device)
            self.model = KModel(repo_id=repo, config=str(self.local / "config.json"), model=str(pth)).to(device).eval()
        else:
            log.info("加载 Kokoro 语音模型 %s（%s）…首次会自动下载", repo, device)
            self.model = KModel(repo_id=repo).to(device).eval()
        en = KPipeline(lang_code="a", repo_id=repo, model=False)

        def en_callable(t):
            try:
                return next(en(t)).phonemes
            except Exception:
                return t

        self.pipe = KPipeline(lang_code="z", repo_id=repo, model=self.model if self.model is not None else False,
                              en_callable=en_callable)
        self._cfg, self._repo, self._en_callable = cfg, repo, en_callable
        from .voice_match import custom_voice_path

        self.voice = voice.get("kokoro_voice", "zf_001")
        self.custom = custom_voice_path(self.voice)
        if self.custom:
            log.info("Kokoro 音色：%s（从声音包仿的，%s）", self.voice, self.custom)
        elif self.voice not in KOKORO_ZH_FEMALE and not self.voice.startswith(("zm_", "af_", "bf_")):
            log.warning("音色 %s 不存在，改用 zf_001（可选：%s…）", self.voice, ", ".join(KOKORO_ZH_FEMALE[:6]))
            self.voice = "zf_001"
        self.speed = float(voice.get("speed", 1.1))
        self.label = f"Kokoro {self.voice}"
        # 音调（半音，0 = 原声；2~4 更像卡通角色，太高会像花栗鼠）
        self.pitch = max(-6.0, min(8.0, float(voice.get("pitch", 0) or 0)))

    def synth(self, text):
        base = self.speed / (2 ** (self.pitch / 12))  # 先放慢，变调后时长正好还原

        def speed(len_ps):  # 长句放慢一点，防止赶
            s = 1.0 if len_ps <= 83 else (1 - (len_ps - 83) / 500 if len_ps < 183 else 0.8)
            return s * base

        voice = str(self.custom) if self.custom else self.voice
        if not self.custom and self.local and (self.local / "voices" / f"{voice}.pt").exists():
            voice = str(self.local / "voices" / f"{voice}.pt")
        if self.ov is not None:
            try:
                return pitch_shift(self._synth_ov(text, voice, speed), self.pitch), 24000
            except Exception as e:  # noqa: BLE001
                log.warning("NPU 语音合成出错（%s），这次起改用 CPU", e)
                self._to_cpu()
        parts = [r.audio for r in self.pipe(text, voice=voice, speed=speed)]
        if not parts:
            return np.zeros(0, dtype=np.float32), 24000
        audio = np.concatenate([p.cpu().numpy() if hasattr(p, "cpu") else np.asarray(p) for p in parts])
        return pitch_shift(audio.astype(np.float32), self.pitch), 24000

    def _synth_ov(self, text, voice, speed) -> np.ndarray:
        pack = self.pipe.load_voice(voice)
        parts = []
        for r in self.pipe(text):   # 管线没有模型时只做“文字 → 音素”
            ps = r.phonemes
            if not ps:
                continue
            ref = pack[min(len(ps), len(pack)) - 1]
            ref = ref.cpu().numpy() if hasattr(ref, "cpu") else np.asarray(ref)
            parts.append(self.ov.infer(ps, ref, speed(len(ps))))
        return np.concatenate(parts).astype(np.float32) if parts else np.zeros(0, dtype=np.float32)

    def _to_cpu(self):
        """NPU 中途出错：换回 PyTorch CPU 版（第一次要几秒加载）。"""
        from kokoro import KModel, KPipeline

        self.ov = None
        if self.local:
            pth = sorted(self.local.glob("*.pth"))[0]
            self.model = KModel(repo_id=self._repo, config=str(self.local / "config.json"), model=str(pth)).to("cpu").eval()
        else:
            self.model = KModel(repo_id=self._repo).to("cpu").eval()
        self.pipe = KPipeline(lang_code="z", repo_id=self._repo, model=self.model, en_callable=self._en_callable)


def _load_kokoro_ov(cfg: dict) -> KokoroOV:
    """语音合成的 NPU 版：要有 NPU、要先准备好模型（npu.bat）。"""
    from . import npu

    if not npu.ready(npu.KOKORO_DIR):
        raise RuntimeError("还没准备 NPU 语音模型（双击 npu.bat，或设置页点“准备模型”）")
    if not npu.has_npu():
        raise RuntimeError("这台电脑没检测到 NPU")
    ov = KokoroOV(npu.model_path(npu.KOKORO_DIR), "NPU")
    w = ov.infer(next(iter(ov.vocab), "a"), np.zeros(KokoroOV.STYLE_DIM, dtype=np.float32), 1.0)   # 先念一下：编译、检查输出正常
    if not np.isfinite(w).all():
        raise RuntimeError("NPU 输出不正常")
    return ov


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


def _kill_with_us(proc):
    """Windows：把拉起的服务放进一个“随我们一起关”的作业对象（Job Object）。
    实测直接点黑窗口的 × 关掉陪伴程序时 atexit 不会执行，服务会一直占着 1.8GB 显存；
    放进作业对象后，我们的进程一没，系统就把它（连同它开的子进程）一起关掉。返回作业句柄（要一直留着）。"""
    if os.name != "nt" or proc is None:
        return None
    try:
        import ctypes
        from ctypes import wintypes

        k32 = ctypes.WinDLL("kernel32", use_last_error=True)

        class IO_COUNTERS(ctypes.Structure):
            _fields_ = [(n, ctypes.c_ulonglong) for n in ("ReadOperationCount", "WriteOperationCount",
                        "OtherOperationCount", "ReadTransferCount", "WriteTransferCount", "OtherTransferCount")]

        class BASIC(ctypes.Structure):
            _fields_ = [("PerProcessUserTimeLimit", ctypes.c_longlong), ("PerJobUserTimeLimit", ctypes.c_longlong),
                        ("LimitFlags", wintypes.DWORD), ("MinimumWorkingSetSize", ctypes.c_size_t),
                        ("MaximumWorkingSetSize", ctypes.c_size_t), ("ActiveProcessLimit", wintypes.DWORD),
                        ("Affinity", ctypes.c_size_t), ("PriorityClass", wintypes.DWORD),
                        ("SchedulingClass", wintypes.DWORD)]

        class EXTENDED(ctypes.Structure):
            _fields_ = [("BasicLimitInformation", BASIC), ("IoInfo", IO_COUNTERS),
                        ("ProcessMemoryLimit", ctypes.c_size_t), ("JobMemoryLimit", ctypes.c_size_t),
                        ("PeakProcessMemoryUsed", ctypes.c_size_t), ("PeakJobMemoryUsed", ctypes.c_size_t)]

        k32.CreateJobObjectW.restype = wintypes.HANDLE
        job = k32.CreateJobObjectW(None, None)
        info = EXTENDED()
        info.BasicLimitInformation.LimitFlags = 0x2000  # JOB_OBJECT_LIMIT_KILL_ON_JOB_CLOSE
        if not k32.SetInformationJobObject(job, 9, ctypes.byref(info), ctypes.sizeof(info)):  # 9 = 扩展限制信息
            raise OSError(ctypes.get_last_error())
        if not k32.AssignProcessToJobObject(job, wintypes.HANDLE(int(proc._handle))):
            raise OSError(ctypes.get_last_error())
        # 进程是挂起启动的（CREATE_SUSPENDED）：先放进作业对象再放它跑，这样它开的子进程（bat 里的 python）
        # 一出生就在作业里。实测先跑后放会有空档：cmd 已经拉起了 python，python 漏在外面，关陪伴程序时它还开着
        ctypes.WinDLL("ntdll").NtResumeProcess(wintypes.HANDLE(int(proc._handle)))
        return job
    except Exception as e:  # noqa: BLE001
        log.warning("没能让语音服务随陪伴程序一起关（点 × 退出时它可能还开着）：%s", e)
        try:   # 无论如何别让它一直挂起
            import ctypes
            ctypes.WinDLL("ntdll").NtResumeProcess(int(proc._handle))
        except Exception:  # noqa: BLE001
            pass
        return None


PID_FILE = Path(tempfile.gettempdir()) / "spiritpal_gptsovits.pid"
# GPT-SoVITS 服务同一时间只挂一套权重，陪伴程序和设置页“试听”共用一个服务。谁切了权重就记在这里，
# 合成前对一下：12-18 实测设置页试听切到“麦花的”，陪伴程序接着两句还是麦花的声音，重启才恢复
WEIGHTS_FILE = Path(tempfile.gettempdir()) / "spiritpal_gptsovits_weights.txt"


def _pid_alive(pid: int) -> bool:
    if pid <= 0:
        return False
    if os.name == "nt":
        import subprocess
        r = subprocess.run(["tasklist", "/FI", f"PID eq {pid}", "/NH"], capture_output=True, text=True)
        return str(pid) in (r.stdout or "")
    try:
        os.kill(pid, 0)
        return True
    except OSError:
        return False


def _port_owner(url: str) -> int:
    """Windows：谁在监听服务的端口（bat 套的 cmd 先退出时，真正的 python 就成了孤儿，只能按端口找）。"""
    if os.name != "nt":
        return 0
    m = re.search(r":(\d+)", url.split("//", 1)[-1])
    port = m.group(1) if m else "9880"
    import subprocess
    r = subprocess.run(["netstat", "-ano", "-p", "TCP"], capture_output=True, text=True)
    for line in (r.stdout or "").splitlines():
        parts = line.split()
        if len(parts) >= 5 and parts[1].endswith(f":{port}") and parts[3].upper() == "LISTENING":
            return int(parts[4])
    return 0


def _kill_tree(pid: int):
    import subprocess
    if os.name == "nt":
        subprocess.run(["taskkill", "/T", "/F", "/PID", str(pid)], capture_output=True)
    else:
        import signal
        try:
            os.killpg(pid, signal.SIGTERM)
        except OSError:
            os.kill(pid, signal.SIGTERM)


def in_quiet_hours(spec: str, now: time.struct_time | None = None) -> bool:
    """spec 形如 "00:00-08:00"（本机时间）；跨零点的 "23:00-07:00" 也行。空 = 不限制。"""
    m = re.fullmatch(r"\s*(\d{1,2}):(\d{2})\s*-\s*(\d{1,2}):(\d{2})\s*", spec or "")
    if not m:
        return False
    h1, m1, h2, m2 = map(int, m.groups())
    t = now or time.localtime()
    cur, a, b = t.tm_hour * 60 + t.tm_min, h1 * 60 + m1, h2 * 60 + m2
    return a <= cur < b if a <= b else (cur >= a or cur < b)


class GptSovitsTTS(TTS):
    """调用自己部署的 GPT-SoVITS api_v2（/tts）。请只用你有权使用的声音。

    填了 launch（启动脚本），服务没开时会自己在后台拉起来，退出时关掉自己拉起的那个。
    quiet_hours 时段（默认不限制；填了的话这段时间显卡给别的程序用）不拉起，已经拉起的也关掉，
    这段时间改用 Kokoro（CPU）说话。"""

    # 合成慢（CPU 版 20 字一句要 3 秒多才出声）：长句在逗号处切开，先合成前半句先念，后半句边念边合成
    split_long = True

    @property
    def streams(self) -> bool:
        """边合成边播（[tts.gptsovits] streaming = false 关掉）。"""
        return bool(self.cfg.get("streaming", True))

    def _params(self, text: str, streaming: bool) -> dict:
        return {
            "text": text, "text_lang": "zh",
            "ref_audio_path": self.ref,
            "prompt_text": self.prompt,
            "prompt_lang": getattr(self, "prompt_lang", None) or self.cfg.get("prompt_lang", "zh"),
            "media_type": "wav", "streaming_mode": streaming, "speed_factor": self.speed,
        }

    def synth_stream(self, text):
        """返回 StreamAudio，后台边收边填（api_v2 流式：第一块是 44 字节 WAV 头，后面是裸 PCM）。
        服务用不了时返回整句（备用声音），调用方两种都能播。"""
        if in_quiet_hours(self.quiet):
            return self._quiet_fallback(text)
        if not self._revive():
            return self._fallback(text, f"连不上 {self.url}")
        self._ensure_weights()
        self._last_label = None
        import struct
        import threading

        import httpx

        from .audio import StreamAudio

        sa = StreamAudio()
        got_header = threading.Event()

        def run():
            buf, header_done, width = b"", False, 2
            try:
                with self.client.stream("POST", self.cfg.get("url", "http://127.0.0.1:9880/tts"),
                                        json=self._params(text, True)) as r:
                    r.raise_for_status()
                    for data in r.iter_bytes():
                        if sa.cancelled:
                            break
                        buf += data
                        if not header_done:
                            if len(buf) < 44:
                                continue
                            if buf[:4] == b"RIFF":
                                ch, rate = struct.unpack("<HI", buf[22:28])
                                width = struct.unpack("<H", buf[34:36])[0] // 8 or 2
                                sa.rate = rate
                                buf = buf[44:]
                            header_done = True
                            got_header.set()
                        n = len(buf) // width * width
                        if n:
                            a = np.frombuffer(buf[:n], dtype=np.int16 if width == 2 else np.int32)
                            sa.append(a.astype(np.float32) / (32768 if width == 2 else 2147483648))
                            buf = buf[n:]
                sa.finish()
            except (httpx.HTTPError, OSError) as e:
                sa.finish(str(e))
            finally:
                got_header.set()
        threading.Thread(target=run, daemon=True, name="gsv-stream").start()
        got_header.wait(30)   # 采样率要在开播前知道
        if sa.done and not len(sa):   # 一点声音都没收到：退回整句合成 / 备用声音
            return self._fallback(text, sa.error or "流式没收到声音")
        return sa


    def __init__(self, cfg: dict, voice: dict):
        import httpx

        self.client = httpx.Client(timeout=60)
        self.cfg = cfg
        self.voice = voice
        self.speed = float(voice.get("speed", 1.1))
        self.url = cfg.get("url", "http://127.0.0.1:9880/tts")
        self.quiet = cfg.get("quiet_hours", "")
        self.proc = None          # 自己拉起的 api_v2 进程
        self._kokoro = None
        # 角色自己的克隆录音（设置页“克隆声音”）优先；没勾“已同意”就不用
        self.ref, self.prompt = cfg.get("ref_audio_path", ""), cfg.get("prompt_text", "")
        self.prompt_lang = cfg.get("prompt_lang", "zh")
        if voice.get("gsv_voice"):
            # 设置页选了声音包（别人训练好的声音）：用它自己的一对权重和参考录音，优先于克隆录音
            from .gsv_voices import find_voice

            v = find_voice(cfg, voice["gsv_voice"])
            if not v:
                raise RuntimeError(f"找不到声音包里的声音 {voice['gsv_voice']}（看 my_voices\\gsv 里的 voices.json）")
            if v["problem"]:
                raise RuntimeError(f"声音“{v['name']}”不能用：{v['problem']}")
            self.ref, self.prompt, self.prompt_lang = v["ref_audio"], v["ref_text"], v["ref_lang"]
            self._weights = (v["gpt_weights"], v["sovits_weights"])
            self.label = f"声音包“{v['name']}”（GPT-SoVITS）"
            log.info("GPT-SoVITS 用声音包里的“%s”", v["name"])
        elif voice.get("clone_audio"):
            from .voice_clone import check

            why = check(voice)
            if why:
                raise RuntimeError(f"克隆声音不能用：{why}")
            self.ref, self.prompt = str(Path(voice["clone_audio"]).resolve()), voice["clone_text"].strip()
            self.label = f"克隆录音 {Path(voice['clone_audio']).name}（GPT-SoVITS）"
            # 克隆真人时先切回通用底模：实测要是还挂着别的角色权重，克隆出来会混进那个角色的音色
            self._weights = (cfg.get("base_gpt_weights", ""), cfg.get("base_sovits_weights", ""))
        else:
            # 用专门训练的角色权重：每次启动都切过去。实测 api_v2 会把最后一次切换写回 tts_infer.yaml，
            # 克隆过一次（切了底模）以后，下次启动角色声音就没了
            self._weights = (cfg.get("gpt_weights", ""), cfg.get("sovits_weights", ""))
            self.label = f"全局设置 {Path(self._weights[0]).stem or '服务默认权重'}（GPT-SoVITS）"
        if not self.ref:
            raise RuntimeError("GPT-SoVITS 没有参考录音：在设置页“声音”里选一段录音")
        if not in_quiet_hours(self.quiet):
            self._ensure_server()
            self._set_weights(*self._weights)

    # ---------------------------------------------------------- 服务的启动和关闭
    def _alive(self) -> bool:
        """端口连得上就算开着（实测服务忙的时候 /docs 要 2 秒以上才回，被误判成没开，又拉了一个）。"""
        import socket
        from urllib.parse import urlparse

        u = urlparse(self.url)
        try:
            with socket.create_connection((u.hostname or "127.0.0.1", u.port or 9880), timeout=1.5):
                return True
        except OSError:
            return False

    def _ensure_server(self):
        if self._alive():
            self._adopt_orphan()
            return
        launch = self.cfg.get("launch", "")
        if not launch:
            raise RuntimeError(f"GPT-SoVITS 服务没开（{self.url}）。在 [tts.gptsovits] 填 launch 可以让程序自己拉起来")
        import subprocess

        log.info("GPT-SoVITS 服务没开，后台启动：%s", launch)
        flags = getattr(subprocess, "CREATE_NO_WINDOW", 0)
        if os.name == "nt":
            flags |= 0x00000004   # CREATE_SUSPENDED：放进作业对象后再跑（见 _kill_with_us）
        self.proc = subprocess.Popen(launch, cwd=str(Path(launch).parent) if Path(launch).exists() else None,
                                     shell=True, creationflags=flags, start_new_session=os.name != "nt",
                                     stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        import atexit

        atexit.register(self.stop_server)
        self._job = _kill_with_us(self.proc)
        try:
            PID_FILE.write_text(str(self.proc.pid), encoding="utf-8")   # 万一漏关，下次启动能认出来接手
        except OSError:
            pass
        deadline = time.time() + float(self.cfg.get("launch_timeout", 60))
        while time.time() < deadline:
            if self._alive():
                time.sleep(0.5)
                if self.proc.poll() is not None:
                    # 端口是别人的服务占着，我们拉起的那个起不来就退了：按“别人开的”处理，不记、不关
                    log.info("GPT-SoVITS 服务已经有人开着了，直接用它")
                    self.proc = None
                    PID_FILE.unlink(missing_ok=True)
                    return
                log.info("GPT-SoVITS 服务起来了")
                return
            if self.proc.poll() is not None:
                break
            time.sleep(1)
        self.stop_server()
        raise RuntimeError("GPT-SoVITS 服务没能启动起来（看看 launch 脚本能不能单独运行）")

    def _adopt_orphan(self):
        """服务已经开着：如果是上次陪伴程序拉起、没关掉的那个（记过 pid），这次接手，退出时一起关。
        用户自己手动开的服务没有记录，不动。"""
        if self.proc is not None or getattr(self, "_orphan", 0):
            return
        try:
            pid = int(PID_FILE.read_text(encoding="utf-8").strip() or 0)
        except (OSError, ValueError):
            return
        if _pid_alive(pid):
            log.info("接手上次没关掉的 GPT-SoVITS 服务（pid %d），退出时一起关", pid)
            self._orphan = pid
            import atexit
            atexit.register(self.stop_server)
        else:
            try:
                PID_FILE.unlink()
            except OSError:
                pass

    def stop_server(self):
        """只关自己拉起的那个（连同它开的子进程），别人开的不动。"""
        orphan, self._orphan = getattr(self, "_orphan", 0), 0
        if orphan:
            log.info("关掉上次留下的 GPT-SoVITS 服务（pid %d）", orphan)
            try:
                owner = _port_owner(self.url)
                _kill_tree(orphan)
                if owner and owner != orphan:
                    _kill_tree(owner)
                PID_FILE.unlink()
            except Exception as e:  # noqa: BLE001
                log.warning("关 GPT-SoVITS 服务失败：%s", e)
        p, self.proc = self.proc, None
        if not p or p.poll() is not None:
            return
        import subprocess

        log.info("关掉自己拉起的 GPT-SoVITS 服务")
        try:
            _kill_tree(p.pid)   # 连同 shell 开的子进程一起关
            PID_FILE.unlink(missing_ok=True)
        except Exception as e:  # noqa: BLE001
            log.warning("关 GPT-SoVITS 服务失败：%s", e)

    def _set_weights(self, gpt: str, sovits: str):
        base = self.cfg.get("url", "http://127.0.0.1:9880/tts").rsplit("/", 1)[0]
        for ep, path in (("set_gpt_weights", gpt), ("set_sovits_weights", sovits)):
            if not path:
                continue
            try:
                self.client.get(f"{base}/{ep}", params={"weights_path": path}).raise_for_status()
            except Exception as e:  # noqa: BLE001
                log.warning("GPT-SoVITS 切换权重失败（%s）：%s", ep, e)
                WEIGHTS_FILE.unlink(missing_ok=True)   # 不确定服务现在挂的是哪套，下次合成前再切一次
                return
        if gpt or sovits:
            try:
                WEIGHTS_FILE.write_text(f"{gpt}\n{sovits}", encoding="utf-8")
            except OSError:
                pass

    def _ensure_weights(self):
        """合成前看服务现在挂的是不是自己这套权重（别的程序、设置页试听可能切走了），不是就切回来。"""
        want = getattr(self, "_weights", ("", ""))
        if not (want[0] or want[1]):
            return
        try:
            cur = WEIGHTS_FILE.read_text(encoding="utf-8")
        except OSError:
            cur = None
        if cur != f"{want[0]}\n{want[1]}":
            log.info("GPT-SoVITS 的权重被切走了，切回这个角色的")
            self._set_weights(*want)

    def warmup(self):
        """第一句要等二十多秒（模型冷启动）：启动时先在后台念一句不播放的，玩家第一次听到时就快了。"""
        try:
            self.synth("嗯。")
        except Exception as e:  # noqa: BLE001
            log.info("GPT-SoVITS 预热没成功（服务可能还没开）：%s", e)

    def _quiet_fallback(self, text):
        """0–8 点：关掉自己拉起的服务，改用 Kokoro（CPU）说。"""
        self._last_label = f"Kokoro {(getattr(self, 'voice', None) or {}).get('kokoro_voice', '')}（安静时段不用 GPT-SoVITS）"
        self.stop_server()
        if self._kokoro is None:
            self._kokoro = KokoroTTS(self.cfg.get("_kokoro", {}) or {}, self.voice)
        return self._kokoro.synth(text)

    def _revive(self) -> bool:
        """服务连不上：自己拉起的那个挂了就重新拉（每分钟最多试一次）。返回服务现在能不能用。
        12-14 实测：服务中途退出后，每句都报“目标计算机积极拒绝”，她一直不出声。"""
        if self._alive():
            return True
        if not self.cfg.get("launch"):
            return False
        if self.proc is not None and self.proc.poll() is not None:
            log.warning("GPT-SoVITS 服务退出了（退出码 %s），重新拉起", self.proc.returncode)
            self.proc = None
            PID_FILE.unlink(missing_ok=True)
        now = time.time()
        if self.proc is not None or now - getattr(self, "_revive_t", 0) < 60:
            return False   # 还在启动中，或者刚试过：这句先用备用声音
        self._revive_t = now

        def bg():   # 在后台拉（CPU 版要 15 秒左右），这期间先用备用声音说，不卡住她
            try:
                self._ensure_server()
                self._set_weights(*self._weights)
            except Exception as e:  # noqa: BLE001
                log.warning("GPT-SoVITS 重新拉起失败：%s（先用备用声音说）", e)
        import threading

        threading.Thread(target=bg, daemon=True, name="gsv-revive").start()
        return False

    def _fallback(self, text, why: str):
        self._last_label = f"Kokoro {(getattr(self, 'voice', None) or {}).get('kokoro_voice', '')}（GPT-SoVITS 用不了：{why}）"
        if not getattr(self, "_fallback_warned", False):
            log.warning("GPT-SoVITS 用不了（%s），先用 Kokoro 说，服务恢复后自动换回", why)
            self._fallback_warned = True
        if self._kokoro is None:
            self._kokoro = KokoroTTS(self.cfg.get("_kokoro", {}) or {}, self.voice)
        return self._kokoro.synth(text)

    def synth(self, text):
        if in_quiet_hours(self.quiet):
            return self._quiet_fallback(text)
        if not self._revive():
            return self._fallback(text, f"连不上 {self.url}")
        self._ensure_weights()
        self._last_label = None
        params = self._params(text, False)
        import httpx

        try:
            r = self.client.post(self.cfg.get("url", "http://127.0.0.1:9880/tts"), json=params)
        except httpx.ConnectError as e:   # 刚才还在，这一下挂了
            return self._fallback(text, str(e))
        r.raise_for_status()
        self._fallback_warned = False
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
            if name == "gptsovits":
                sub = {**sub, "_kokoro": cfg.get("kokoro", {}) or {}}   # 安静时段改用 Kokoro
            t = cls(sub, voice) if name != "none" else NoTTS()
            if name != engine:
                log.warning("语音引擎 %s 不可用，已改用 %s", engine, name)
            return t
        except Exception as e:
            log.warning("语音引擎 %s 初始化失败：%s", name, e)
    return NoTTS()
