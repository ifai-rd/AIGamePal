"""“看一眼”：截一张屏幕图交给本地大模型看（图片只在你电脑里，不上传）。

需要能看图的模型：qwen3.5 系列本身就能看图（Ollama 里显示 vision）。
游戏用“全屏独占”时有些电脑截出来是黑的，改成“无边框窗口”就行。
"""
from __future__ import annotations

import base64
import io
import logging
import re

log = logging.getLogger("spiritpal.vision")

# 玩家这么说的时候，顺手截一张图给她看
LOOK_WORDS = re.compile(r"你看|看看|看一下|看下|瞧瞧|瞅瞅|看这|看我|看那|这是什么|这是啥|这什么|屏幕|画面|这个怎么|这里怎么|这个东西|这个字")


def grab_screen(max_side: int = 1024) -> tuple[str | None, str]:
    """返回 (JPEG 的 base64, 说明)。失败返回 (None, 原因)。"""
    try:
        import mss
        import numpy as np
    except ImportError:
        return None, "缺少截图组件 mss，请重新运行 setup.bat"
    try:
        with mss.mss() as sct:
            mon = sct.monitors[1] if len(sct.monitors) > 1 else sct.monitors[0]
            shot = sct.grab(mon)
            arr = np.asarray(shot)[:, :, :3][:, :, ::-1]  # BGRA → RGB
    except Exception as e:  # noqa: BLE001
        return None, f"截图失败：{e}"
    if arr.size == 0 or float(arr.mean()) < 3 and float(arr.std()) < 2:
        return None, "截到的画面是全黑的：游戏可能是“全屏独占”模式，改成“无边框窗口”就能看到了"
    return encode_jpeg(arr, max_side), "ok"


def encode_jpeg(arr, max_side: int = 1024, quality: int = 80) -> str:
    """缩小到最长边 max_side 再压成 JPEG（图越小，大模型看得越快、越省显存）。"""
    import numpy as np

    h, w = arr.shape[:2]
    k = max(1, int(np.ceil(max(h, w) / max_side)))
    small = arr[::k, ::k]
    try:
        from PIL import Image

        buf = io.BytesIO()
        Image.fromarray(np.ascontiguousarray(small)).save(buf, "JPEG", quality=quality)
        return base64.b64encode(buf.getvalue()).decode()
    except ImportError:
        from PySide6.QtCore import QBuffer, QByteArray, QIODevice
        from PySide6.QtGui import QImage

        a = np.ascontiguousarray(small)
        img = QImage(a.data, a.shape[1], a.shape[0], 3 * a.shape[1], QImage.Format_RGB888)
        ba = QByteArray()
        b = QBuffer(ba)
        b.open(QIODevice.WriteOnly)
        img.save(b, "JPG", quality)
        return base64.b64encode(bytes(ba)).decode()


class RecentScreens:
    """最近几秒的画面（站长 12-12：道具说明、剧情字幕一点就没了，按说话键时她已经看不到）。

    后台每 every 秒截一张，压成 JPEG 只放在内存里，超过 keep 秒的扔掉，不写硬盘。
    按说话键时 pick() 挑一张“和现在差别最大”的旧画面一起给她看；画面几乎没变就不挑，省得多看一张。
    只在 should_run() 为真时截（在游戏里、模型能看图）。CPU 占用：每 2 秒一次截图 + 缩小 + 压缩，几十毫秒。
    """

    def __init__(self, every: float = 2.0, keep: float = 10.0, max_side: int = 1024, should_run=None, grab=None):
        import threading

        self.every, self.keep, self.max_side = float(every), float(keep), int(max_side)
        self.should_run = should_run or (lambda: True)
        self._grab = grab or self._grab_screen
        self._frames: list[tuple[float, str, object]] = []   # (时间, JPEG base64, 小缩略图)
        self._lock = threading.Lock()
        self._stop = threading.Event()
        self._thread = None

    def _grab_screen(self):
        """返回 (JPEG base64, 缩略图) 或 None。"""
        img, _why, th = grab_screen_with_thumb(self.max_side)
        return (img, th) if img else None

    def start(self):
        import threading

        if self._thread:
            return
        self._thread = threading.Thread(target=self._loop, daemon=True, name="recent-screens")
        self._thread.start()

    def stop(self):
        self._stop.set()

    def _loop(self):
        import time

        while not self._stop.wait(self.every):
            try:
                if not self.should_run():
                    with self._lock:
                        self._frames.clear()
                    continue
                self.add(self._grab(), time.time())
            except Exception as e:  # noqa: BLE001
                log.debug("回看截图失败：%s", e)

    def add(self, got, t: float):
        if not got:
            return
        img, th = got
        with self._lock:
            self._frames.append((t, img, th))
            newest = max(f[0] for f in self._frames)
            self._frames = [f for f in self._frames if newest - f[0] <= self.keep]

    def pick(self, now_thumb, now: float, min_age: float = 1.0, min_diff: float = 12.0):
        """挑一张和现在差别最大的旧画面（至少 min_age 秒前），返回 (JPEG base64, 几秒前) 或 None。"""
        import numpy as np

        with self._lock:
            frames = [f for f in self._frames if min_age <= now - f[0] <= self.keep]
        if not frames or now_thumb is None:
            return None
        best, best_d = None, 0.0
        for t, img, th in frames:
            d = float(np.abs(th.astype(np.float32) - now_thumb.astype(np.float32)).mean())
            if d > best_d:
                best, best_d = (img, now - t), d
        return best if best_d >= min_diff else None


def thumb(arr):
    """32×18 的灰度缩略图，用来比两张画面差多少。"""
    import numpy as np

    h, w = arr.shape[:2]
    ys = (np.arange(18) * h // 18).clip(0, h - 1)
    xs = (np.arange(32) * w // 32).clip(0, w - 1)
    small = arr[ys][:, xs].astype(np.float32)
    return small @ np.array([0.3, 0.59, 0.11], dtype=np.float32)


def grab_screen_with_thumb(max_side: int = 1024):
    """和 grab_screen 一样，另外返回缩略图：(JPEG base64 或 None, 说明, 缩略图或 None)。"""
    try:
        import mss
        import numpy as np
    except ImportError:
        return None, "缺少截图组件 mss，请重新运行 setup.bat", None
    try:
        with mss.mss() as sct:
            mon = sct.monitors[1] if len(sct.monitors) > 1 else sct.monitors[0]
            arr = np.asarray(sct.grab(mon))[:, :, :3][:, :, ::-1]
    except Exception as e:  # noqa: BLE001
        return None, f"截图失败：{e}", None
    if arr.size == 0 or float(arr.mean()) < 3 and float(arr.std()) < 2:
        return None, "截到的画面是全黑的：游戏可能是“全屏独占”模式，改成“无边框窗口”就能看到了", None
    return encode_jpeg(arr, max_side), "ok", thumb(arr)
