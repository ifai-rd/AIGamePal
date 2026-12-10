"""全局快捷键：按住说话（键盘或鼠标侧键）+ 几个组合键。游戏在前台时也能用。"""
from __future__ import annotations

import logging
import time

log = logging.getLogger("spiritpal.hotkey")

MODS = {"ctrl", "alt", "shift"}


def _norm_key(k) -> str | None:
    from pynput import keyboard

    if isinstance(k, keyboard.KeyCode):
        if k.char:
            c = k.char
            # Ctrl 按住时 char 可能是控制字符，回退到 vk
            if len(c) == 1 and ord(c) < 32 and k.vk:
                return chr(k.vk).lower() if 48 <= k.vk <= 90 else None
            return c.lower()
        if k.vk:
            if 48 <= k.vk <= 90:
                return chr(k.vk).lower()
            if k.vk == 192:
                return "`"
        return None
    name = getattr(k, "name", None) or ""
    for m in MODS:
        if name.startswith(m):
            return m
    return name or None


class Hotkeys:
    def __init__(self, cfg: dict, on_ptt_down, on_ptt_up, combos: dict):
        """combos: {"ctrl+alt+t": callback, ...}"""
        self.ptt = (cfg.get("push_to_talk") or "`").lower()
        self.on_down, self.on_up = on_ptt_down, on_ptt_up
        self.combos = {}
        for spec, cb in combos.items():
            if spec:
                parts = [p.strip().lower() for p in spec.split("+")]
                self.combos[(frozenset(p for p in parts if p in MODS), parts[-1])] = cb
        self.held: set[str] = set()
        self.ptt_down = False
        self._kb = self._mouse = None

    def start(self):
        from pynput import keyboard, mouse

        self._kb = keyboard.Listener(on_press=self._press, on_release=self._release)
        self._kb.daemon = True
        self._kb.start()
        if self.ptt.startswith("mouse_"):
            self._mouse = mouse.Listener(on_click=self._click)
            self._mouse.daemon = True
            self._mouse.start()
        log.info("按住 [%s] 说话", self.ptt)

    def _press(self, k):
        name = _norm_key(k)
        if not name:
            return
        first = name not in self.held
        self.held.add(name)
        if name == self.ptt and not self.ptt_down and not (self.held & MODS):
            self.ptt_down = True
            self.on_down()
            return
        if first and name not in MODS:
            mods = frozenset(self.held & MODS)
            cb = self.combos.get((mods, name))
            if cb:
                try:
                    cb()
                except Exception:
                    log.exception("快捷键回调失败")

    def _release(self, k):
        name = _norm_key(k)
        if not name:
            return
        self.held.discard(name)
        if name == self.ptt and self.ptt_down:
            self.ptt_down = False
            self.on_up()

    def _click(self, x, y, button, pressed):
        want = {"mouse_x1": "x1", "mouse_x2": "x2", "mouse_middle": "middle"}.get(self.ptt)
        if getattr(button, "name", "") != want:
            return
        if pressed and not self.ptt_down:
            self.ptt_down = True
            self.on_down()
        elif not pressed and self.ptt_down:
            self.ptt_down = False
            self.on_up()
