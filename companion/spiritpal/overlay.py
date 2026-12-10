"""桌面悬浮立绘 + 字幕 + 托盘菜单（PySide6）。
窗口置顶、透明、鼠标穿透，游戏用“无边框窗口”模式时会显示在游戏画面上。"""
from __future__ import annotations

import math
import random
import re
import time
from pathlib import Path

from PySide6.QtCore import QObject, QPointF, QRectF, Qt, QTimer, Signal
from PySide6.QtGui import QAction, QColor, QFont, QIcon, QPainter, QPainterPath, QPixmap, QRadialGradient
from PySide6.QtSvg import QSvgRenderer
from PySide6.QtWidgets import QApplication, QLineEdit, QMenu, QSystemTrayIcon, QWidget


def _variant(svg: str, show: set[str], hide: set[str]) -> bytes:
    def repl(m):
        gid = m.group(1)
        rest = re.sub(r'\s*style="display:none"', "", m.group(2))
        if gid in hide:
            return f'<g id="{gid}" style="display:none"{rest}>'
        return f'<g id="{gid}"{rest}>'

    ids = show | hide
    pattern = r'<g id="(' + "|".join(map(re.escape, ids)) + r')"([^>]*)>'
    return re.sub(pattern, repl, svg).encode("utf-8")


class UiBus(QObject):
    """工作线程 → 界面线程 的信号。"""
    sig_subtitle = Signal(str, float)
    sig_speaking = Signal(bool)
    sig_status = Signal(str)
    sig_listening = Signal(bool)
    sig_user = Signal(str)
    sig_level = Signal(float)
    sig_call = Signal(object)

    def __init__(self):
        super().__init__()
        self.sig_call.connect(lambda fn: fn(), Qt.QueuedConnection)

    def call_soon(self, fn):
        """从任意线程把函数切到界面线程执行。"""
        self.sig_call.emit(fn)

    # 给其它模块用的普通方法（线程安全）
    def subtitle(self, text, secs): self.sig_subtitle.emit(text, float(secs))
    def speaking(self, on): self.sig_speaking.emit(bool(on))
    def status(self, text): self.sig_status.emit(text)
    def listening(self, on): self.sig_listening.emit(bool(on))
    def user_text(self, text): self.sig_user.emit(text)
    def level(self, v): self.sig_level.emit(float(v))


class AvatarWindow(QWidget):
    def __init__(self, persona, cfg: dict, bus: UiBus):
        super().__init__(None, Qt.FramelessWindowHint | Qt.WindowStaysOnTopHint | Qt.Tool
                         | Qt.WindowTransparentForInput | Qt.WindowDoesNotAcceptFocus)
        self.setAttribute(Qt.WA_TranslucentBackground)
        self.setAttribute(Qt.WA_ShowWithoutActivating)
        self.cfg = cfg
        self.persona = persona
        self.size_px = int(cfg.get("size", 220))
        self.setWindowOpacity(float(cfg.get("opacity", 0.96)))
        av = persona.get("avatar", default={}) or {}
        self.bubble_color = QColor(av.get("bubble_color", "#1b1b24"))
        self.text_color = QColor(av.get("text_color", "#fff3dc"))
        self.accent = QColor(av.get("accent_color", "#ffd36b"))
        self.load_avatar(persona.dir / av.get("file", "avatar.svg"))

        self.sub_text, self.sub_until = "", 0.0
        self.user_line, self.user_until = "", 0.0
        self.status_text = ""
        self.speaking = False
        self.listening = False
        self.mouth_level = 0.0
        self.blink_until, self.next_blink = 0.0, time.time() + 3
        self.t0 = time.time()
        self.hop = 0.0

        w = max(self.size_px + 160, 380)
        self.resize(w, int(self.size_px * 1.2) + 150)
        self._place()

        bus.sig_subtitle.connect(self.on_subtitle)
        bus.sig_speaking.connect(self.on_speaking)
        bus.sig_status.connect(lambda s: setattr(self, "status_text", s))
        bus.sig_listening.connect(self.on_listening)
        bus.sig_user.connect(self.on_user)
        bus.sig_level.connect(lambda v: setattr(self, "mouth_level", v))
        self.timer = QTimer(self)
        self.timer.timeout.connect(self.update)
        self.timer.start(33)

    def load_avatar(self, path: Path):
        self.renderers = {}
        if path.suffix.lower() == ".svg" and path.exists():
            src = path.read_text(encoding="utf-8")
            for eyes in ("eyes_open", "eyes_closed"):
                for mouth in ("mouth_closed", "mouth_open", "mouth_smile"):
                    show = {eyes, mouth}
                    hide = {"eyes_open", "eyes_closed", "mouth_closed", "mouth_open", "mouth_smile"} - show
                    self.renderers[(eyes, mouth)] = QSvgRenderer(_variant(src, show, hide))
            self.pixmap = None
        else:
            self.pixmap = QPixmap(str(path)) if path.exists() else None

    def _place(self):
        scr = QApplication.primaryScreen().availableGeometry()
        mx, my = int(self.cfg.get("margin_x", 40)), int(self.cfg.get("margin_y", 120))
        a = self.cfg.get("anchor", "right_bottom")
        x = scr.right() - self.width() - mx if "right" in a else scr.left() + mx
        y = scr.bottom() - self.height() - my if "bottom" in a else scr.top() + my
        self.move(x, y)

    # ---------------------------------------------------------------- 事件
    def on_subtitle(self, text, secs):
        self.sub_text, self.sub_until = text, time.time() + secs
        self.hop = 1.0

    def on_speaking(self, on):
        self.speaking = on

    def on_listening(self, on):
        self.listening = on

    def on_user(self, text):
        self.user_line, self.user_until = text, time.time() + 6

    # ---------------------------------------------------------------- 绘制
    def paintEvent(self, _):
        now = time.time()
        t = now - self.t0
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        p.setRenderHint(QPainter.SmoothPixmapTransform)
        W = self.width()
        S = self.size_px
        bob = math.sin(t * 2 * math.pi * 0.55) * 6
        if self.hop > 0:
            bob -= math.sin((1 - self.hop) * math.pi) * 12
            self.hop = max(0.0, self.hop - 0.06)
        ax = (W - S) / 2
        ay = 20 + bob

        # 光晕（说话/听的时候更亮）
        glow = 0.35 + 0.15 * math.sin(t * 2) + (0.25 if self.speaking else 0) + (0.2 if self.listening else 0)
        g = QRadialGradient(QPointF(W / 2, ay + S * 0.62), S * 0.75)
        c = QColor(self.accent)
        c.setAlphaF(min(0.6, glow * 0.5))
        g.setColorAt(0, c)
        c2 = QColor(self.accent)
        c2.setAlphaF(0)
        g.setColorAt(1, c2)
        p.setBrush(g)
        p.setPen(Qt.NoPen)
        p.drawEllipse(QPointF(W / 2, ay + S * 0.62), S * 0.75, S * 0.75)

        # 眨眼
        if now > self.next_blink:
            self.blink_until = now + 0.12
            self.next_blink = now + random.uniform(2.5, 6)
        eyes = "eyes_closed" if now < self.blink_until else "eyes_open"
        if self.speaking:
            mouth = "mouth_open" if (self.mouth_level > 0.02 or (int(t * 8) % 2 == 0 and self.mouth_level == 0)) else "mouth_closed"
        else:
            mouth = "mouth_smile" if now < self.sub_until else "mouth_closed"
        target = QRectF(ax, ay, S, S * 1.2)
        if self.renderers:
            r = self.renderers.get((eyes, mouth)) or next(iter(self.renderers.values()))
            r.render(p, target)
        elif self.pixmap:
            p.drawPixmap(target.toRect(), self.pixmap)

        y = ay + S * 1.2 + 6
        # 状态（🎤 / 思考中）
        st = "● 正在听…" if self.listening else self.status_text
        if st:
            p.setFont(QFont("Microsoft YaHei UI", 10))
            p.setPen(self.accent)
            p.drawText(QRectF(0, y, W, 20), Qt.AlignHCenter, st)
            y += 22
        # 玩家刚说的话
        if self.user_line and now < self.user_until:
            p.setFont(QFont("Microsoft YaHei UI", 10))
            p.setPen(QColor(200, 220, 255, 220))
            p.drawText(QRectF(10, y, W - 20, 20), Qt.AlignHCenter | Qt.TextSingleLine, "你：" + self.user_line[:30])
            y += 22
        # 字幕气泡
        if self.sub_text and now < self.sub_until:
            p.setFont(QFont("Microsoft YaHei UI", 12, QFont.DemiBold))
            box = QRectF(12, y, W - 24, 200)
            br = p.boundingRect(box.adjusted(14, 10, -14, -10), Qt.TextWordWrap | Qt.AlignHCenter, self.sub_text)
            bubble = QRectF(12, y, W - 24, br.height() + 22)
            path = QPainterPath()
            path.addRoundedRect(bubble, 14, 14)
            bc = QColor(self.bubble_color)
            bc.setAlphaF(0.86)
            p.fillPath(path, bc)
            p.setPen(self.accent)
            p.drawPath(path)
            p.setPen(self.text_color)
            p.drawText(bubble.adjusted(14, 10, -14, -10), Qt.TextWordWrap | Qt.AlignHCenter, self.sub_text)
        p.end()


class ChatInput(QLineEdit):
    """打字聊天的小输入框。"""

    def __init__(self, on_submit):
        super().__init__(None)
        self.setWindowFlags(Qt.FramelessWindowHint | Qt.WindowStaysOnTopHint | Qt.Tool)
        self.setPlaceholderText("跟阿萤说点什么…（回车发送，Esc 取消）")
        self.setStyleSheet("QLineEdit{font:15px 'Microsoft YaHei UI';padding:10px 14px;border-radius:12px;"
                           "background:#1b1b24;color:#fff3dc;border:2px solid #ffd36b;}")
        self.resize(520, 46)
        self.on_submit = on_submit
        self.returnPressed.connect(self._submit)

    def popup(self, placeholder: str | None = None):
        if placeholder:
            self.setPlaceholderText(placeholder)
        scr = QApplication.primaryScreen().availableGeometry()
        self.move(scr.center().x() - self.width() // 2, scr.bottom() - 220)
        self.clear()
        self.show()
        self.raise_()
        self.activateWindow()
        self.setFocus()

    def keyPressEvent(self, e):
        if e.key() == Qt.Key_Escape:
            self.hide()
            return
        super().keyPressEvent(e)

    def _submit(self):
        t = self.text().strip()
        self.hide()
        if t:
            self.on_submit(t)


def make_tray(app, persona, actions: dict) -> QSystemTrayIcon:
    icon_path = persona.dir / (persona.get("avatar", "file", default="avatar.svg"))
    pm = QPixmap(64, 64)
    pm.fill(Qt.transparent)
    if icon_path.suffix == ".svg" and icon_path.exists():
        r = QSvgRenderer(str(icon_path))
        pp = QPainter(pm)
        r.render(pp, QRectF(4, 0, 56, 64))
        pp.end()
    tray = QSystemTrayIcon(QIcon(pm), app)
    tray.setToolTip(f"灵伴 SpiritPal · {persona.name}")
    menu = QMenu()
    for label, fn in actions.items():
        if label == "-":
            menu.addSeparator()
            continue
        a = QAction(label, menu)
        a.triggered.connect(fn)
        menu.addAction(a)
    tray.setContextMenu(menu)
    tray._menu = menu  # 防止被回收
    tray.show()
    return tray
