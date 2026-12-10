"""麦克风录音（按住说话）和语音播放（可打断）。"""
from __future__ import annotations

import logging
import threading

import numpy as np

log = logging.getLogger("spiritpal.audio")

STT_RATE = 16000


def _find_device(name_part: str, kind: str):
    if not name_part:
        return None
    import sounddevice as sd

    for i, d in enumerate(sd.query_devices()):
        ch = d["max_input_channels"] if kind == "input" else d["max_output_channels"]
        if ch > 0 and name_part.lower() in d["name"].lower():
            return i
    log.warning("没找到名字包含 %r 的%s设备，用系统默认", name_part, "输入" if kind == "input" else "输出")
    return None


def resample(audio: np.ndarray, src: int, dst: int) -> np.ndarray:
    if src == dst or len(audio) == 0:
        return audio.astype(np.float32)
    n = int(round(len(audio) * dst / src))
    x_old = np.linspace(0, 1, len(audio), endpoint=False)
    x_new = np.linspace(0, 1, n, endpoint=False)
    return np.interp(x_new, x_old, audio).astype(np.float32)


class Recorder:
    """按下 start()，松开 stop() 拿到 16kHz 单声道 float32。"""

    def __init__(self, device_name: str = ""):
        self.device = _find_device(device_name, "input")
        self._chunks: list[np.ndarray] = []
        self._stream = None
        self._rate = STT_RATE
        self.level = 0.0  # 当前音量（给界面显示）

    def start(self):
        import sounddevice as sd

        if self._stream is not None:
            return
        self._chunks = []
        try:
            info = sd.query_devices(self.device, "input")
            self._rate = int(info["default_samplerate"]) or STT_RATE
        except Exception:
            self._rate = STT_RATE

        def cb(indata, frames, t, status):
            mono = indata[:, 0].copy() if indata.ndim > 1 else indata.copy()
            self._chunks.append(mono)
            self.level = float(np.sqrt(np.mean(mono * mono)) if len(mono) else 0)

        self._stream = sd.InputStream(samplerate=self._rate, channels=1, dtype="float32",
                                      device=self.device, callback=cb)
        self._stream.start()

    def stop(self) -> np.ndarray:
        s, self._stream = self._stream, None
        if s is not None:
            try:
                s.stop()
                s.close()
            except Exception:
                pass
        self.level = 0.0
        if not self._chunks:
            return np.zeros(0, dtype=np.float32)
        audio = np.concatenate(self._chunks)
        self._chunks = []
        return resample(audio, self._rate, STT_RATE)


class Player:
    """顺序播放音频片段；stop() 立刻打断。播放时回调 on_level 给嘴型动画用。"""

    def __init__(self, device_name: str = "", volume: float = 1.0):
        self.device = _find_device(device_name, "output")
        self.volume = volume
        self._stop = threading.Event()
        self.playing = False
        self.on_level = None

    def stop(self):
        self._stop.set()

    def play(self, audio: np.ndarray, rate: int) -> bool:
        """阻塞播放，返回 False 表示被打断。"""
        import sounddevice as sd

        if audio is None or len(audio) == 0:
            return True
        self._stop.clear()
        audio = np.clip(audio.astype(np.float32) * self.volume, -1, 1)
        block = max(256, rate // 50)  # 20ms 一块
        pos = 0
        self.playing = True
        try:
            with sd.OutputStream(samplerate=rate, channels=1, dtype="float32", device=self.device,
                                 blocksize=block) as out:
                while pos < len(audio):
                    if self._stop.is_set():
                        return False
                    chunk = audio[pos: pos + block]
                    pos += block
                    if self.on_level:
                        self.on_level(float(np.sqrt(np.mean(chunk * chunk))))
                    out.write(chunk.reshape(-1, 1))
        finally:
            self.playing = False
            if self.on_level:
                self.on_level(0.0)
        return True
