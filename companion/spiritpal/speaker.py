"""把一句句文字变成语音并播放，同时把字幕发到游戏里和悬浮窗。
合成和播放分两个线程：播第 1 句时已经在合成第 2 句，减少停顿。"""
from __future__ import annotations

import logging
import queue
import threading
import time

from .tts import clean_for_speech

log = logging.getLogger("spiritpal.speaker")


class Speaker:
    def __init__(self, tts, player, link, ui=None):
        self.tts, self.player, self.link, self.ui = tts, player, link, ui
        self._text_q: queue.Queue = queue.Queue()
        self._audio_q: queue.Queue = queue.Queue(maxsize=3)
        self._gen = 0  # 打断时自增，旧任务作废
        self._busy = 0
        self._lock = threading.Lock()
        self.muted = False
        self.hush = None  # 返回 True 时一个字都不说（过场动画）：已经在说的掐掉，排着的丢掉
        threading.Thread(target=self._hush_loop, daemon=True, name="hush").start()
        threading.Thread(target=self._synth_loop, daemon=True, name="tts").start()
        threading.Thread(target=self._play_loop, daemon=True, name="play").start()

    @property
    def busy(self) -> bool:
        return self._busy > 0 or not self._text_q.empty() or not self._audio_q.empty() or self.player.playing

    def say(self, text: str, emote: str | None = None):
        text = text.strip()
        if not text:
            return
        with self._lock:
            self._busy += 1
        self._text_q.put((self._gen, text, emote))

    def stop(self):
        """立刻闭嘴（按下说话键时打断自己）。"""
        self._gen += 1
        self.player.stop()
        for q in (self._text_q, self._audio_q):
            try:
                while True:
                    q.get_nowait()
                    with self._lock:
                        self._busy = max(0, self._busy - 1)
            except queue.Empty:
                pass
        self.link.talking(False)
        self.link.clear()
        if self.ui:
            self.ui.speaking(False)

    def _hushed(self) -> bool:
        try:
            return bool(self.hush and self.hush())
        except Exception:
            return False

    def _hush_loop(self):
        """说着说着进了过场动画：0.25 秒内闭嘴，字幕也撤掉。"""
        while True:
            time.sleep(0.25)
            if self.busy and self._hushed():
                log.info("进了过场动画，闭嘴")
                self.stop()

    def _synth_loop(self):
        while True:
            gen, text, emote = self._text_q.get()
            if gen != self._gen:
                with self._lock:
                    self._busy = max(0, self._busy - 1)
                continue
            spoken = clean_for_speech(text)
            audio, rate = None, 24000
            if spoken and not self.muted:
                try:
                    audio, rate = self.tts.synth(spoken)
                except Exception as e:
                    log.warning("语音合成失败：%s", e)
            self._audio_q.put((gen, text, emote, audio, rate))

    def _play_loop(self):
        while True:
            gen, text, emote, audio, rate = self._audio_q.get()
            try:
                if gen != self._gen:
                    continue
                if self._hushed():
                    log.info("过场动画里不说：%s", text)
                    continue
                n = len(audio) if audio is not None else 0
                dur = n / rate if n else max(1.8, len(text) * 0.2)
                log.info("💬 %s", text)
                self.link.say(text, dur + 1.2)
                self.link.talking(True, dur + 1)
                if emote:
                    self.link.emote(emote)
                if self.ui:
                    self.ui.subtitle(text, dur + 1.5)
                    self.ui.speaking(True)
                if n:
                    self.player.play(audio, rate)
                else:
                    end = time.time() + dur
                    while time.time() < end and gen == self._gen:
                        time.sleep(0.05)
            finally:
                with self._lock:
                    self._busy = max(0, self._busy - 1)
                if self._audio_q.empty() and self._text_q.empty():
                    self.link.talking(False)
                    if self.ui:
                        self.ui.speaking(False)
