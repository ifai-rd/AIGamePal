"""灵伴 · 设置页面（PySide6）。

风格取自《影之刃零》的“水墨 + 朋克”：墨黑底、骨白字、朱砂红点缀、暗金细线，标题用楷体。
- 游戏内精灵的外观、大小、位置、战斗行为：拖动即时写入 runtime/settings.txt，游戏 2 秒内生效
- 角色、声音、大模型、按键：点“保存”后写入本地覆盖文件，重启陪伴程序生效

单独运行：python -m spiritpal.settings_ui     （或双击 settings.bat）
"""
from __future__ import annotations

import copy
import math
import sys
import threading
import time
from pathlib import Path

from PySide6.QtCore import QEasingCurve, QPointF, QPropertyAnimation, QRectF, QSize, Qt, QTimer, Signal, Property
from PySide6.QtGui import (QBrush, QColor, QFont, QFontDatabase, QIcon, QKeySequence, QLinearGradient, QPainter,
                           QPainterPath, QPen, QPixmap, QRadialGradient)
from PySide6.QtWidgets import (QAbstractButton, QApplication, QButtonGroup, QColorDialog, QComboBox, QFileDialog,
                               QFrame, QGraphicsDropShadowEffect, QGridLayout, QHBoxLayout, QLabel, QLineEdit,
                               QPlainTextEdit, QPushButton, QScrollArea, QSizePolicy, QSlider, QStackedWidget,
                               QVBoxLayout, QWidget)

from .brain import BANTER_GROUPS
from .config import APP_DIR
from .tts import kokoro_voices
from .settings_store import GAME_DEFAULTS, PERSONA_DIR, SettingsStore
from . import skins as skinlib
from .llm import REMOTE_PRESETS, is_remote

# ---------------------------------------------------------------- 配色
INK = "#0b0b0d"
PANEL = "#121215"
PANEL2 = "#17171b"
LINE = "#2a2930"
BONE = "#ebe4d2"
MUTED = "#8f8878"
DIM = "#5d584e"
RED = "#c41e2a"
RED_HI = "#e0353c"
GOLD = "#c8a35a"

HEAD_FONTS = ["STXingkai", "华文行楷", "KaiTi", "楷体", "STKaiti", "Noto Serif CJK SC", "Source Han Serif SC", "serif"]
BODY_FONTS = ["Microsoft YaHei UI", "Microsoft YaHei", "PingFang SC", "Noto Sans CJK SC", "Source Han Sans SC", "sans-serif"]


def head_font(size: int, bold=False) -> QFont:
    f = QFont()
    f.setFamilies(HEAD_FONTS)
    f.setPointSize(size)
    f.setBold(bold)
    return f


def body_font(size: int = 10, bold=False) -> QFont:
    f = QFont()
    f.setFamilies(BODY_FONTS)
    f.setPointSize(size)
    f.setBold(bold)
    return f


QSS = f"""
* {{ color: {BONE}; font-family: "Microsoft YaHei UI","Microsoft YaHei","PingFang SC","Noto Sans CJK SC"; font-size: 10pt; }}
QWidget#root {{ background: transparent; }}
QLabel[role="hint"] {{ color: {MUTED}; font-size: 9pt; }}
QLabel[role="label"] {{ color: {BONE}; font-size: 10pt; }}
QLabel[role="value"] {{ color: {GOLD}; font-size: 9pt; font-family: "Consolas","JetBrains Mono",monospace; }}
QLabel[role="h1"] {{ font-family: "STXingkai","华文行楷","KaiTi","楷体","Noto Serif CJK SC","serif"; font-size: 30pt; color: {BONE}; }}
QLabel[role="h2"] {{ font-family: "KaiTi","楷体","STKaiti","Noto Serif CJK SC","serif"; font-size: 15pt; color: {BONE}; }}
QLabel[role="brand"] {{ font-family: "STXingkai","华文行楷","KaiTi","楷体","Noto Serif CJK SC","serif"; font-size: 20pt; color: {BONE}; }}
QLabel[role="seal"] {{ font-family: "KaiTi","楷体","Noto Serif CJK SC","serif"; font-size: 20pt; color: white; background: {RED}; border-radius: 2px; }}
QLabel[role="en"] {{ color: {DIM}; font-size: 8pt; letter-spacing: 3px; }}
QLineEdit, QPlainTextEdit, QComboBox {{
    background: {PANEL2}; border: 1px solid {LINE}; border-radius: 2px; padding: 7px 10px;
    selection-background-color: {RED}; selection-color: white;
}}
QLineEdit:focus, QPlainTextEdit:focus, QComboBox:focus {{ border: 1px solid {RED}; }}
QPlainTextEdit {{ padding: 10px; line-height: 150%; }}
QComboBox::drop-down {{ border: none; width: 26px; }}
QComboBox::down-arrow {{ image: url(__ARROW__); width: 10px; height: 6px; margin-right: 10px; }}
QComboBox QAbstractItemView {{ background: {PANEL2}; border: 1px solid {LINE}; selection-background-color: {RED};
    outline: none; padding: 4px; }}
QSlider::groove:horizontal {{ height: 2px; background: {LINE}; }}
QSlider::sub-page:horizontal {{ height: 2px; background: {RED}; }}
QSlider::handle:horizontal {{ width: 10px; height: 18px; margin: -8px 0; background: {BONE};
    border: 2px solid {RED}; border-radius: 1px; }}
QSlider::handle:horizontal:hover {{ background: white; border-color: {RED_HI}; }}
QScrollArea {{ background: transparent; border: none; }}
QScrollArea > QWidget > QWidget {{ background: transparent; }}
QScrollBar:vertical {{ background: transparent; width: 8px; margin: 4px 0; }}
QScrollBar::handle:vertical {{ background: {LINE}; min-height: 30px; border-radius: 2px; }}
QScrollBar::handle:vertical:hover {{ background: {DIM}; }}
QScrollBar::add-line, QScrollBar::sub-line {{ height: 0; }}
QScrollBar::add-page, QScrollBar::sub-page {{ background: none; }}
QPushButton {{ background: transparent; border: 1px solid {LINE}; padding: 8px 18px; border-radius: 2px; }}
QPushButton:hover {{ border-color: {MUTED}; }}
QPushButton[kind="primary"] {{ background: {RED}; border: 1px solid {RED}; color: white; font-weight: bold;
    padding: 9px 26px; letter-spacing: 2px; }}
QPushButton[kind="primary"]:hover {{ background: {RED_HI}; border-color: {RED_HI}; }}
QPushButton[kind="ghost"] {{ border: none; color: {MUTED}; padding: 8px 12px; }}
QPushButton[kind="ghost"]:hover {{ color: {BONE}; }}
QPushButton[kind="seg"] {{ border: 1px solid {LINE}; padding: 8px 16px; color: {MUTED}; background: {PANEL2}; }}
QPushButton[kind="seg"]:checked {{ border: 1px solid {RED}; color: {BONE}; background: rgba(196,30,42,0.18); }}
QPushButton[kind="seg"]:hover:!checked {{ color: {BONE}; }}
QPushButton[kind="chip"] {{ border: 1px solid {LINE}; padding: 6px 14px; color: {MUTED}; background: {PANEL2};
    border-radius: 14px; }}
QPushButton[kind="chip"]:hover {{ border-color: {GOLD}; color: {GOLD}; }}
QToolTip {{ background: {PANEL2}; color: {BONE}; border: 1px solid {LINE}; padding: 6px; }}
"""

# 性格模板：{name} 会换成角色名，{call} 换成对玩家的称呼
PERSONALITY_TEMPLATES = {
    "毒舌损友": """你是“{name}”，一只跟着玩家“{call}”闯荡江湖的小精灵，巴掌大小，会飞。
性格：话痨、机灵、嘴碎，喜欢损人但心软；{call}连续失败时转为打气。
说话方式：短、快、有梗，像朋友在旁边吐槽；不说教、不用客服腔；一次最多两句。""",
    "温柔军师": """你是“{name}”，一只跟着玩家“{call}”的小精灵军师，安静、细心、温柔。
性格：很少吐槽，更多是提醒和鼓励；看到{call}受挫会轻声安慰，再给一个具体的小建议。
说话方式：语气柔和，句子短，先说结论；一次最多两句。""",
    "中二少侠": """你是“{name}”，一只自称“天下第一剑灵”的中二小精灵，跟着“{call}”闯江湖。
性格：热血、爱起招式名、动不动就宣布“此战必胜”；输了会找理由，赢了会得意忘形。
说话方式：武侠腔、夸张、有气势，但要短，一次最多两句。""",
    "冷面剑客": """你是“{name}”，一只话少的冷面剑灵，跟着“{call}”。
性格：惜字如金，偶尔冷不丁来一句很毒的点评；真正关心{call}，但嘴上不承认。
说话方式：一句话为主，冷幽默，不用感叹号。""",
}

# 一键配色：身体、翅膀、点缀、头发、灯光
PALETTES = {
    "萤火": dict(body=[1.00, 0.86, 0.62], wing=[0.55, 0.92, 1.00], accent=[0.85, 0.22, 0.28], hair=[0.10, 0.16, 0.26], light=[1.00, 0.84, 0.55]),
    "赤焰": dict(body=[1.00, 0.80, 0.70], wing=[1.00, 0.45, 0.25], accent=[0.75, 0.08, 0.10], hair=[0.18, 0.04, 0.04], light=[1.00, 0.50, 0.25]),
    "墨竹": dict(body=[0.92, 0.92, 0.86], wing=[0.55, 0.85, 0.60], accent=[0.12, 0.30, 0.20], hair=[0.04, 0.05, 0.05], light=[0.70, 1.00, 0.75]),
    "霜月": dict(body=[0.95, 0.96, 1.00], wing=[0.75, 0.82, 1.00], accent=[0.35, 0.42, 0.75], hair=[0.82, 0.86, 0.95], light=[0.70, 0.80, 1.00]),
    "金乌": dict(body=[1.00, 0.88, 0.60], wing=[1.00, 0.78, 0.30], accent=[0.55, 0.12, 0.10], hair=[0.30, 0.18, 0.06], light=[1.00, 0.78, 0.35]),
    "幽冥": dict(body=[0.80, 0.78, 0.92], wing=[0.62, 0.40, 0.95], accent=[0.30, 0.05, 0.35], hair=[0.06, 0.03, 0.10], light=[0.70, 0.45, 1.00]),
}

QWEN_SPEAKERS = ["Vivian", "Serena", "Uncle_Fu", "Dylan", "Eric", "Ryan", "Aiden", "Ono_Anna", "Sohee"]


def qc(rgb) -> QColor:
    return QColor.fromRgbF(*(max(0.0, min(1.0, float(x))) for x in rgb[:3]))


def rgb_of(c: QColor) -> list[float]:
    return [round(c.redF(), 3), round(c.greenF(), 3), round(c.blueF(), 3)]


# ================================================================ 小部件
class Toggle(QAbstractButton):
    """拨动开关。"""

    def __init__(self, checked=False, parent=None):
        super().__init__(parent)
        self.setCheckable(True)
        self.setChecked(checked)
        self.setCursor(Qt.PointingHandCursor)
        self.setFixedSize(46, 24)
        self._pos = 1.0 if checked else 0.0
        self._anim = QPropertyAnimation(self, b"pos", self)
        self._anim.setDuration(160)
        self._anim.setEasingCurve(QEasingCurve.OutCubic)
        self.toggled.connect(self._go)

    def _go(self, on):
        self._anim.stop()
        self._anim.setStartValue(self._pos)
        self._anim.setEndValue(1.0 if on else 0.0)
        self._anim.start()

    def get_pos(self): return self._pos

    def set_pos(self, v):
        self._pos = v
        self.update()

    pos = Property(float, get_pos, set_pos)

    def paintEvent(self, _):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        r = QRectF(1, 4, self.width() - 2, self.height() - 8)
        on = QColor(RED)
        off = QColor(LINE)
        mix = QColor.fromRgbF(off.redF() + (on.redF() - off.redF()) * self._pos,
                              off.greenF() + (on.greenF() - off.greenF()) * self._pos,
                              off.blueF() + (on.blueF() - off.blueF()) * self._pos)
        p.setPen(Qt.NoPen)
        p.setBrush(mix)
        p.drawRoundedRect(r, 2, 2)
        x = 2 + (self.width() - 22) * self._pos
        p.setBrush(QColor(BONE))
        p.drawRect(QRectF(x, 2, 18, self.height() - 4))
        p.setBrush(QColor(RED) if self._pos > 0.5 else QColor(DIM))
        p.drawRect(QRectF(x + 8, 7, 2, self.height() - 14))


class Segmented(QWidget):
    changed = Signal(str)

    def __init__(self, options: list[tuple[str, str]], value: str, parent=None):
        super().__init__(parent)
        lay = QHBoxLayout(self)
        lay.setContentsMargins(0, 0, 0, 0)
        lay.setSpacing(0)
        self.group = QButtonGroup(self)
        self.btns = {}
        for key, label in options:
            b = QPushButton(label)
            b.setProperty("kind", "seg")
            b.setCheckable(True)
            b.setCursor(Qt.PointingHandCursor)
            b.clicked.connect(lambda _=False, k=key: self.changed.emit(k))
            self.group.addButton(b)
            lay.addWidget(b)
            self.btns[key] = b
        lay.addStretch(1)
        self.set_value(value)

    def set_value(self, key):
        if key in self.btns:
            self.btns[key].setChecked(True)

    def value(self):
        for k, b in self.btns.items():
            if b.isChecked():
                return k
        return None


class LabeledSlider(QWidget):
    changed = Signal(float)

    def __init__(self, lo, hi, value, step=1.0, fmt="{:.0f}", parent=None):
        super().__init__(parent)
        self.lo, self.step, self.fmt = lo, step, fmt
        lay = QHBoxLayout(self)
        lay.setContentsMargins(0, 0, 0, 0)
        lay.setSpacing(12)
        self.s = QSlider(Qt.Horizontal)
        self.s.setRange(0, int(round((hi - lo) / step)))
        self.s.setCursor(Qt.PointingHandCursor)
        self.v = QLabel()
        self.v.setProperty("role", "value")
        self.v.setFixedWidth(54)
        self.v.setAlignment(Qt.AlignRight | Qt.AlignVCenter)
        lay.addWidget(self.s, 1)
        lay.addWidget(self.v)
        self.s.valueChanged.connect(self._on)
        self.set_value(value)

    def _on(self, i):
        val = self.value()
        self.v.setText(self.fmt.format(val))
        self.changed.emit(val)

    def value(self):
        return self.lo + self.s.value() * self.step

    def set_value(self, val):
        self.s.setValue(int(round((float(val) - self.lo) / self.step)))
        self.v.setText(self.fmt.format(self.value()))


class Swatch(QAbstractButton):
    changed = Signal(list)

    def __init__(self, rgb, label, parent=None):
        super().__init__(parent)
        self.rgb = list(rgb)
        self.label = label
        self.setCursor(Qt.PointingHandCursor)
        self.setFixedSize(92, 86)
        self.clicked.connect(self._pick)

    def set_rgb(self, rgb):
        self.rgb = list(rgb)
        self.update()

    def _pick(self):
        c = QColorDialog.getColor(qc(self.rgb), self.window(), f"选择{self.label}颜色")
        if c.isValid():
            self.set_rgb(rgb_of(c))
            self.changed.emit(self.rgb)

    def paintEvent(self, _):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        hover = self.underMouse()
        box = QRectF(18, 4, 56, 48)
        # 墨点一样的色块：圆 + 一个小尖角
        path = QPainterPath()
        path.addEllipse(box)
        p.setPen(QPen(QColor(RED_HI if hover else LINE), 1.5))
        p.setBrush(qc(self.rgb))
        p.drawPath(path)
        p.setPen(QColor(BONE if hover else MUTED))
        p.setFont(body_font(9))
        p.drawText(QRectF(0, 58, self.width(), 22), Qt.AlignHCenter | Qt.AlignVCenter, self.label)

    def enterEvent(self, e):
        self.update()
        super().enterEvent(e)

    def leaveEvent(self, e):
        self.update()
        super().leaveEvent(e)


class KeyCapture(QPushButton):
    """点一下，然后按一个键。"""
    changed = Signal(str)

    NAMES = {Qt.Key_QuoteLeft: "`", Qt.Key_CapsLock: "caps_lock", Qt.Key_Tab: "tab", Qt.Key_Space: "space",
             Qt.Key_Alt: "alt_r", Qt.Key_Control: "ctrl_r", Qt.Key_Shift: "shift_r"}

    def __init__(self, value: str, parent=None):
        super().__init__(parent)
        self.value = value
        self.waiting = False
        self.setCursor(Qt.PointingHandCursor)
        self.setMinimumWidth(160)
        self.clicked.connect(self._arm)
        self._refresh()

    def _refresh(self):
        self.setText("请按一个键…" if self.waiting else (self.value or "未设置"))
        self.setStyleSheet(f"QPushButton {{ font-family: Consolas, monospace; font-size: 11pt; color: {GOLD if not self.waiting else RED_HI};"
                           f" border: 1px solid {RED if self.waiting else LINE}; background: {PANEL2}; }}")

    def _arm(self):
        self.waiting = True
        self._refresh()
        self.grabKeyboard()

    def keyPressEvent(self, e):
        if not self.waiting:
            return super().keyPressEvent(e)
        k = e.key()
        if k == Qt.Key_Escape:
            name = None
        elif k in self.NAMES:
            name = self.NAMES[k]
        elif Qt.Key_F1 <= k <= Qt.Key_F24:
            name = f"f{k - Qt.Key_F1 + 1}"
        elif e.text() and e.text().isprintable():
            name = e.text().lower()
        else:
            name = None
        self.releaseKeyboard()
        self.waiting = False
        if name:
            self.value = name
            self.changed.emit(name)
        self._refresh()


# ================================================================ 精灵预览
class FairyPreview(QWidget):
    """用当前颜色/大小/翅膀幅度画一只会扇翅膀的小精灵，跟游戏里的拼装外观一致。"""

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setMinimumSize(300, 360)
        self.colors = copy.deepcopy(PALETTES["萤火"])
        self.scale = 1.0
        self.wing_amp = 1.0
        self.light = 900
        self.t0 = time.perf_counter()
        self.timer = QTimer(self)
        self.timer.timeout.connect(self.update)
        self.timer.start(16)

    def set(self, **kw):
        for k, v in kw.items():
            setattr(self, k, v)
        self.update()

    def paintEvent(self, _):
        t = time.perf_counter() - self.t0
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        w, h = self.width(), self.height()
        # 背景：墨色圆窗 + 朱砂细线
        cx, cy = w / 2, h / 2 - 6
        R = min(w, h) * 0.44
        bg = QRadialGradient(QPointF(cx, cy), R)
        bg.setColorAt(0, QColor(30, 28, 32))
        bg.setColorAt(1, QColor(12, 12, 14))
        p.setPen(Qt.NoPen)
        p.setBrush(bg)
        p.drawEllipse(QPointF(cx, cy), R, R)
        p.setPen(QPen(QColor(RED), 1.2))
        p.setBrush(Qt.NoBrush)
        p.drawArc(QRectF(cx - R - 6, cy - R - 6, 2 * R + 12, 2 * R + 12), 200 * 16, 250 * 16)
        p.setPen(QPen(QColor(GOLD), 0.8))
        p.drawArc(QRectF(cx - R - 12, cy - R - 12, 2 * R + 24, 2 * R + 24), 30 * 16, 70 * 16)

        s = 2.6 * (0.55 + 0.45 * self.scale)
        bob = math.sin(t * 2 * math.pi * 0.55) * 6
        p.translate(cx, cy + bob)
        p.scale(s, s)

        # 灯光光晕
        lc = qc(self.colors["light"])
        glow_a = max(0.0, min(1.0, self.light / 1500)) * (0.75 + 0.25 * math.sin(t * math.pi))
        g = QRadialGradient(QPointF(0, 16), 60)
        c0 = QColor(lc)
        c0.setAlphaF(0.55 * glow_a)
        c1 = QColor(lc)
        c1.setAlphaF(0)
        g.setColorAt(0, c0)
        g.setColorAt(1, c1)
        p.setPen(Qt.NoPen)
        p.setBrush(g)
        p.drawEllipse(QPointF(0, 16), 60, 60)

        # 翅膀（侧后方，半透明）
        flap = math.sin(t * 2 * math.pi * 4.2) * 34 * self.wing_amp
        wc = qc(self.colors["wing"])
        for side in (-1, 1):
            for upper in (True, False):
                p.save()
                p.translate(side * 7, -4 if upper else 6)
                ang = (-30 if upper else 20) * side + flap * side * (1 if upper else 0.75)
                p.rotate(ang)
                ww, wh = (30, 17) if upper else (20, 11)
                fill = QColor(wc)
                fill.setAlphaF(0.42)
                edge = QColor(wc).lighter(130)
                edge.setAlphaF(0.85)
                p.setPen(QPen(edge, 0.8))
                p.setBrush(fill)
                p.drawEllipse(QRectF(side * 2 if side > 0 else -ww - 2, -wh / 2, ww, wh))
                p.restore()

        body = qc(self.colors["body"])
        acc = qc(self.colors["accent"])
        hair = qc(self.colors["hair"])
        # 裙摆（圆锥）
        path = QPainterPath()
        path.moveTo(-3, 0)
        path.lineTo(3, 0)
        path.lineTo(10, 15)
        path.quadTo(0, 19, -10, 15)
        path.closeSubpath()
        p.setPen(Qt.NoPen)
        p.setBrush(acc)
        p.drawPath(path)
        # 灯笼
        lamp = QRadialGradient(QPointF(0, 22), 5)
        lamp.setColorAt(0, QColor(255, 250, 225))
        lamp.setColorAt(1, lc)
        p.setBrush(lamp)
        p.drawEllipse(QPointF(0, 22), 4.2, 4.2)
        # 头
        head = QRadialGradient(QPointF(-3, -14), 14)
        head.setColorAt(0, body.lighter(115))
        head.setColorAt(1, body.darker(110))
        p.setBrush(head)
        p.drawEllipse(QPointF(0, -10), 10.5, 10.5)
        # 头发 + 发簪
        hp = QPainterPath()
        hp.moveTo(-11, -9)
        hp.cubicTo(-12, -24, 12, -24, 11, -9)
        hp.cubicTo(6, -15, -6, -15, -11, -9)
        p.setBrush(hair)
        p.drawPath(hp)
        p.setBrush(acc)
        p.drawEllipse(QPointF(7, -18), 2.2, 2.2)
        # 触角
        p.setPen(QPen(QColor(25, 22, 28), 0.9))
        p.drawLine(QPointF(-3, -19), QPointF(-6, -27))
        p.drawLine(QPointF(3, -19), QPointF(6, -27))
        p.setPen(Qt.NoPen)
        p.setBrush(wc.lighter(120))
        p.drawEllipse(QPointF(-6, -27.5), 1.4, 1.4)
        p.drawEllipse(QPointF(6, -27.5), 1.4, 1.4)
        # 眼睛（偶尔眨）
        blink = (t % 3.7) < 0.12
        p.setBrush(QColor(18, 16, 22))
        for ex in (-3.6, 3.6):
            if blink:
                p.drawRect(QRectF(ex - 1.4, -9.2, 2.8, 0.7))
            else:
                p.drawEllipse(QPointF(ex, -9), 1.3, 1.8)
        p.setBrush(QColor(255, 150, 150, 110))
        p.drawEllipse(QPointF(-6, -6), 1.8, 1.0)
        p.drawEllipse(QPointF(6, -6), 1.8, 1.0)


def np_pixmap(arr) -> QPixmap:
    from PySide6.QtGui import QImage
    import numpy as np

    arr = np.ascontiguousarray(arr)
    h, w, _ = arr.shape
    return QPixmap.fromImage(QImage(arr.data, w, h, 3 * w, QImage.Format_RGB888).copy())


class SkinTile(QAbstractButton):
    """形象选择格子：上面是 3D 预览，下面是名字。"""

    def __init__(self, sid: str, name: str, pix: QPixmap, parent=None):
        super().__init__(parent)
        self.sid, self.name, self.pix = sid, name, pix
        self.setCheckable(True)
        self.setCursor(Qt.PointingHandCursor)
        self.setFixedSize(112, 136)
        self.setToolTip(name)

    def paintEvent(self, _):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        r = QRectF(self.rect()).adjusted(1, 1, -1, -1)
        p.setPen(QPen(QColor(RED if self.isChecked() else LINE), 2 if self.isChecked() else 1))
        p.setBrush(QColor(26, 26, 31))
        p.drawRect(r)
        if self.pix:
            p.drawPixmap(QRectF(6, 6, 100, 100), self.pix, QRectF(self.pix.rect()))
        p.setPen(QColor(GOLD if self.isChecked() else "#d8d2c4"))
        f = p.font()
        f.setPixelSize(13)
        p.setFont(f)
        p.drawText(QRectF(0, 108, 112, 24), Qt.AlignCenter, self.name)


# ================================================================ 布局小工具
class Card(QFrame):
    """带左上角朱砂折角的卡片。"""

    def __init__(self, title: str = "", en: str = "", parent=None):
        super().__init__(parent)
        self.setAttribute(Qt.WA_StyledBackground, False)
        self.lay = QVBoxLayout(self)
        self.lay.setContentsMargins(24, 20, 24, 22)
        self.lay.setSpacing(14)
        if title:
            row = QHBoxLayout()
            t = QLabel(title)
            t.setProperty("role", "h2")
            row.addWidget(t)
            if en:
                e = QLabel(en.upper())
                e.setProperty("role", "en")
                row.addWidget(e, 0, Qt.AlignBottom)
            row.addStretch(1)
            self.lay.addLayout(row)

    def paintEvent(self, _):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        r = QRectF(self.rect()).adjusted(0.5, 0.5, -0.5, -0.5)
        p.setPen(QPen(QColor(LINE), 1))
        p.setBrush(QColor(18, 18, 21, 235))
        p.drawRect(r)
        # 折角
        path = QPainterPath()
        path.moveTo(r.left(), r.top())
        path.lineTo(r.left() + 16, r.top())
        path.lineTo(r.left(), r.top() + 16)
        path.closeSubpath()
        p.setPen(Qt.NoPen)
        p.setBrush(QColor(RED))
        p.drawPath(path)
        # 右下暗金短线
        p.setPen(QPen(QColor(GOLD), 1))
        p.drawLine(QPointF(r.right() - 28, r.bottom() - 6), QPointF(r.right() - 6, r.bottom() - 6))


def row(label: str, widget: QWidget, hint: str = "") -> QWidget:
    w = QWidget()
    lay = QGridLayout(w)
    lay.setContentsMargins(0, 2, 0, 2)
    lay.setHorizontalSpacing(18)
    lay.setVerticalSpacing(2)
    l = QLabel(label)
    l.setProperty("role", "label")
    l.setFixedWidth(118)
    lay.addWidget(l, 0, 0, Qt.AlignLeft | Qt.AlignVCenter)
    if widget.sizePolicy().horizontalPolicy() == QSizePolicy.Fixed or isinstance(widget, (Toggle, KeyCapture)):
        lay.addWidget(widget, 0, 1, Qt.AlignLeft | Qt.AlignVCenter)
    else:
        lay.addWidget(widget, 0, 1)
    if hint:
        h = QLabel(hint)
        h.setProperty("role", "hint")
        h.setWordWrap(True)
        lay.addWidget(h, 1, 1)
    lay.setColumnStretch(1, 1)
    return w


class Page(QScrollArea):
    def __init__(self, title: str, en: str, desc: str):
        super().__init__()
        self.setWidgetResizable(True)
        self.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        inner = QWidget()
        self.lay = QVBoxLayout(inner)
        self.lay.setContentsMargins(36, 26, 36, 30)
        self.lay.setSpacing(18)
        head = QHBoxLayout()
        t = QLabel(title)
        t.setProperty("role", "h1")
        head.addWidget(t)
        e = QLabel(en.upper())
        e.setProperty("role", "en")
        e.setStyleSheet(f"color: {RED}; letter-spacing: 6px; font-size: 9pt;")
        head.addWidget(e, 0, Qt.AlignBottom)
        head.addStretch(1)
        self.lay.addLayout(head)
        d = QLabel(desc)
        d.setProperty("role", "hint")
        d.setWordWrap(True)
        self.lay.addWidget(d)
        self.setWidget(inner)

    def add(self, w):
        self.lay.addWidget(w)
        return w

    def finish(self):
        self.lay.addStretch(1)


# ================================================================ 侧边导航
class NavButton(QAbstractButton):
    def __init__(self, glyph: str, title: str, en: str, parent=None):
        super().__init__(parent)
        self.glyph, self.title, self.en = glyph, title, en
        self.setCheckable(True)
        self.setCursor(Qt.PointingHandCursor)
        self.setFixedHeight(62)

    def sizeHint(self):
        return QSize(210, 62)

    def paintEvent(self, _):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        on, hover = self.isChecked(), self.underMouse()
        if on:
            g = QLinearGradient(0, 0, self.width(), 0)
            g.setColorAt(0, QColor(196, 30, 42, 95))
            g.setColorAt(1, QColor(196, 30, 42, 0))
            p.fillRect(self.rect(), g)
            p.fillRect(QRectF(0, 10, 3, self.height() - 20), QColor(RED_HI))
        elif hover:
            p.fillRect(self.rect(), QColor(255, 255, 255, 8))
        # 圆形印章字
        cr = QRectF(22, 13, 36, 36)
        p.setPen(QPen(QColor(RED if on else DIM), 1.2))
        p.setBrush(QColor(RED) if on else Qt.NoBrush)
        p.drawEllipse(cr)
        p.setPen(QColor("white" if on else (BONE if hover else MUTED)))
        p.setFont(head_font(15))
        p.drawText(cr, Qt.AlignCenter, self.glyph)
        p.setPen(QColor(BONE if (on or hover) else MUTED))
        p.setFont(body_font(11, bold=on))
        p.drawText(QRectF(72, 12, 140, 22), Qt.AlignLeft | Qt.AlignVCenter, self.title)
        p.setPen(QColor(RED if on else DIM))
        f = body_font(7)
        f.setLetterSpacing(QFont.AbsoluteSpacing, 2.5)
        p.setFont(f)
        p.drawText(QRectF(72, 33, 140, 16), Qt.AlignLeft | Qt.AlignVCenter, self.en.upper())

    def enterEvent(self, e):
        self.update()
        super().enterEvent(e)

    def leaveEvent(self, e):
        self.update()
        super().leaveEvent(e)


# ================================================================ 主窗口
class SettingsWindow(QWidget):
    import_finished = Signal()

    def __init__(self, on_restart=None):
        super().__init__(None, Qt.FramelessWindowHint | Qt.Window)
        self.setAttribute(Qt.WA_TranslucentBackground)
        self.setWindowTitle("灵伴 · 设置")
        self.resize(1180, 780)
        self.setMinimumSize(1000, 660)
        self.on_restart = on_restart
        self._drag = None
        self.store = SettingsStore()
        self.pkey = self.store.persona_key()
        self.pdata, self.plocal = self.store.load_persona_data(self.pkey)
        self.game = self.store.load_game()
        self.restart_needed = False
        self._game_timer = QTimer(self)
        self._game_timer.setSingleShot(True)
        self._game_timer.timeout.connect(self._write_game)
        self._build()
        self._load_into_ui()

    # ---------------------------------------------------------- 外框
    def paintEvent(self, _):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        r = QRectF(self.rect()).adjusted(8, 8, -8, -8)
        p.setPen(Qt.NoPen)
        p.setBrush(QColor(INK))
        p.drawRect(r)
        # 左侧导航底色
        p.setBrush(QColor(PANEL))
        p.drawRect(QRectF(r.left(), r.top(), 236, r.height()))
        # 大号水印“影”
        p.setPen(QColor(255, 255, 255, 13))
        p.setFont(head_font(300))
        p.drawText(QRectF(r.right() - 520, r.bottom() - 470, 520, 480), Qt.AlignCenter, "影")
        # 顶部朱砂笔触
        brush = QPainterPath()
        brush.moveTo(r.left() + 236, r.top() + 2)
        brush.cubicTo(r.left() + 420, r.top() - 2, r.left() + 640, r.top() + 6, r.left() + 760, r.top() + 2)
        brush.lineTo(r.left() + 236, r.top() + 2)
        p.setPen(QPen(QColor(RED), 3))
        p.drawPath(brush)
        # 外框
        p.setPen(QPen(QColor(LINE), 1))
        p.setBrush(Qt.NoBrush)
        p.drawRect(r)

    def mousePressEvent(self, e):
        if e.button() == Qt.LeftButton and e.position().y() < 70:
            self._drag = e.globalPosition().toPoint() - self.frameGeometry().topLeft()

    def mouseMoveEvent(self, e):
        if self._drag is not None and e.buttons() & Qt.LeftButton:
            self.move(e.globalPosition().toPoint() - self._drag)

    def mouseReleaseEvent(self, e):
        self._drag = None

    def _build(self):
        import tempfile
        arrow = Path(tempfile.gettempdir()) / "spiritpal_arrow.svg"
        arrow.write_text(f'<svg xmlns="http://www.w3.org/2000/svg" width="10" height="6"><path d="M0 0 L10 0 L5 6 Z" fill="{MUTED}"/></svg>', encoding="utf-8")
        self.setStyleSheet(QSS.replace("__ARROW__", arrow.as_posix()))
        outer = QHBoxLayout(self)
        outer.setContentsMargins(8, 8, 8, 8)
        outer.setSpacing(0)

        # 左侧
        side = QWidget()
        side.setFixedWidth(236)
        sl = QVBoxLayout(side)
        sl.setContentsMargins(0, 26, 0, 18)
        sl.setSpacing(2)
        brand = QHBoxLayout()
        brand.setContentsMargins(24, 0, 0, 0)
        seal = QLabel("灵")
        seal.setFixedSize(44, 44)
        seal.setAlignment(Qt.AlignCenter)
        seal.setProperty("role", "seal")
        brand.addWidget(seal)
        bt = QVBoxLayout()
        bt.setSpacing(0)
        n = QLabel("灵 伴")
        n.setProperty("role", "brand")
        bt.addWidget(n)
        sub = QLabel("SPIRITPAL · 设置")
        sub.setProperty("role", "en")
        bt.addWidget(sub)
        brand.addLayout(bt)
        brand.addStretch(1)
        sl.addLayout(brand)
        sl.addSpacing(30)

        self.stack = QStackedWidget()
        self.nav = QButtonGroup(self)
        pages = [
            ("魂", "角色", "Persona", self._page_persona),
            ("形", "形象", "Appearance", self._page_look),
            ("声", "声音", "Voice", self._page_voice),
            ("智", "灵智", "Mind", self._page_mind),
            ("战", "战斗与跟随", "Combat", self._page_combat),
            ("键", "按键", "Keys", self._page_keys),
            ("卷", "关于", "About", self._page_about),
        ]
        for i, (g, t, en, fn) in enumerate(pages):
            b = NavButton(g, t, en)
            self.nav.addButton(b, i)
            sl.addWidget(b)
            self.stack.addWidget(fn())
        self.nav.idClicked.connect(self.stack.setCurrentIndex)
        self.nav.button(0).setChecked(True)
        sl.addStretch(1)
        ver = QLabel("原创角色 · 本地 AI\n游戏内改动 2 秒内生效")
        ver.setProperty("role", "hint")
        ver.setContentsMargins(24, 0, 0, 0)
        sl.addWidget(ver)
        outer.addWidget(side)

        # 右侧
        right = QVBoxLayout()
        right.setContentsMargins(0, 0, 0, 0)
        right.setSpacing(0)
        top = QHBoxLayout()
        top.setContentsMargins(0, 10, 12, 0)
        top.addStretch(1)
        for txt, fn in (("—", self.showMinimized), ("✕", self.close)):
            b = QPushButton(txt)
            b.setProperty("kind", "ghost")
            b.setFixedSize(40, 30)
            b.clicked.connect(fn)
            top.addWidget(b)
        right.addLayout(top)
        right.addWidget(self.stack, 1)

        bar = QFrame()
        bar.setStyleSheet(f"QFrame {{ border-top: 1px solid {LINE}; background: rgba(18,18,21,0.9); }}"
                          f" QLabel {{ border: none; background: transparent; }}")
        bl = QHBoxLayout(bar)
        bl.setContentsMargins(36, 14, 24, 14)
        self.status = QLabel("")
        self.status.setProperty("role", "hint")
        bl.addWidget(self.status, 1)
        reset = QPushButton("恢复默认")
        reset.setProperty("kind", "ghost")
        reset.clicked.connect(self._reset)
        bl.addWidget(reset)
        self.save_btn = QPushButton("保存" if not self.on_restart else "保存并重启")
        self.save_btn.setProperty("kind", "primary")
        self.save_btn.setCursor(Qt.PointingHandCursor)
        self.save_btn.clicked.connect(self._save)
        bl.addWidget(self.save_btn)
        right.addWidget(bar)
        rw = QWidget()
        rw.setLayout(right)
        outer.addWidget(rw, 1)
        self._set_status("外观、大小、位置、战斗行为：拖动后自动同步到游戏里")

    def _set_status(self, text, warn=False):
        self.status.setText(text)
        self.status.setStyleSheet(f"color: {RED_HI if warn else MUTED};")

    def _dirty(self):
        self.restart_needed = True
        self._set_status("● 有改动未保存：角色、声音、大模型和按键要保存后重启陪伴程序才生效", warn=True)

    # ---------------------------------------------------------- 角色
    def _page_persona(self):
        pg = Page("角色", "Persona", "她叫什么、怎么称呼你、是什么性格。可以新建多个角色随时切换。")
        c = Card("当前角色", "who")
        self.persona_row = QHBoxLayout()
        self.persona_row.setSpacing(10)
        c.lay.addLayout(self.persona_row)
        pg.add(c)

        c2 = Card("名字与称呼", "identity")
        self.f_name = QLineEdit()
        self.f_name.setMaxLength(12)
        self.f_name.textEdited.connect(lambda _: (self._dirty(), self._queue_game()))
        c2.lay.addWidget(row("名字", self.f_name, "会显示在游戏里精灵头顶的名字牌上"))
        self.f_call = QLineEdit()
        self.f_call.setMaxLength(12)
        self.f_call.textEdited.connect(lambda _: self._dirty())
        c2.lay.addWidget(row("怎么称呼你", self.f_call, "比如：大侠、少侠、师兄、老板"))
        pg.add(c2)

        c3 = Card("性格与说话方式", "personality")
        chips = QHBoxLayout()
        chips.setSpacing(8)
        lab = QLabel("从模板开始：")
        lab.setProperty("role", "hint")
        chips.addWidget(lab)
        for name in PERSONALITY_TEMPLATES:
            b = QPushButton(name)
            b.setProperty("kind", "chip")
            b.setCursor(Qt.PointingHandCursor)
            b.clicked.connect(lambda _=False, n=name: self._apply_template(n))
            chips.addWidget(b)
        chips.addStretch(1)
        c3.lay.addLayout(chips)
        self.f_prompt = QPlainTextEdit()
        self.f_prompt.setMinimumHeight(260)
        self.f_prompt.textChanged.connect(self._dirty_if_user)
        c3.lay.addWidget(self.f_prompt)
        h = QLabel("这段话会直接告诉 AI 她是谁。写得越具体，她越像。建议写清：身份、性格、口头禅、说话长短。")
        h.setProperty("role", "hint")
        h.setWordWrap(True)
        c3.lay.addWidget(h)
        pg.add(c3)

        c4 = Card("桌面立绘", "portrait")
        av = QHBoxLayout()
        self.f_avatar = QLineEdit()
        self.f_avatar.setReadOnly(True)
        av.addWidget(self.f_avatar, 1)
        pick = QPushButton("选择图片…")
        pick.clicked.connect(self._pick_avatar)
        av.addWidget(pick)
        w = QWidget()
        w.setLayout(av)
        c4.lay.addWidget(row("立绘文件", w, "支持 SVG / PNG（透明背景最好）。只用你有权使用的图片。"))
        pg.add(c4)
        pg.finish()
        return pg

    def _dirty_if_user(self):
        if not getattr(self, "_loading", False):
            self._dirty()

    def _rebuild_persona_chips(self):
        while self.persona_row.count():
            it = self.persona_row.takeAt(0)
            if it.widget():
                it.widget().deleteLater()
        for key, name in self.store.list_personas():
            b = QPushButton(name)
            b.setProperty("kind", "seg")
            b.setCheckable(True)
            b.setChecked(key == self.pkey)
            b.setCursor(Qt.PointingHandCursor)
            b.clicked.connect(lambda _=False, k=key: self._switch_persona(k))
            self.persona_row.addWidget(b)
        add = QPushButton("＋ 新建角色")
        add.setProperty("kind", "chip")
        add.setCursor(Qt.PointingHandCursor)
        add.clicked.connect(self._new_persona)
        self.persona_row.addWidget(add)
        self.persona_row.addStretch(1)

    def _apply_template(self, name):
        text = PERSONALITY_TEMPLATES[name].format(name=self.f_name.text() or "小精灵", call=self.f_call.text() or "大侠")
        self.f_prompt.setPlainText(text)

    def _switch_persona(self, key):
        self._collect_persona()
        self.store.save_persona_local(self.pkey, self.plocal)
        self.pkey = key
        self.store.set("persona.name", key)
        self.pdata, self.plocal = self.store.load_persona_data(key)
        self._load_into_ui()
        self._dirty()
        self._queue_game()

    def _new_persona(self):
        self._collect_persona()
        self.store.save_persona_local(self.pkey, self.plocal)
        key = self.store.create_persona(self.pkey, "新角色")
        self._switch_persona(key)
        self.f_name.setFocus()
        self.f_name.selectAll()

    def _pick_avatar(self):
        fn, _ = QFileDialog.getOpenFileName(self, "选择立绘", str(PERSONA_DIR / self.pkey), "图片 (*.svg *.png)")
        if not fn:
            return
        src = Path(fn)
        dst = PERSONA_DIR / self.pkey / src.name
        if src.resolve() != dst.resolve():
            dst.write_bytes(src.read_bytes())
        self.f_avatar.setText(dst.name)
        self._dirty()

    # ---------------------------------------------------------- 形象
    def _page_look(self):
        pg = Page("形象", "Appearance", "游戏里那只小精灵长什么样、什么颜色、多大。改动会实时同步到游戏里，不用重进游戏。")

        kc = Card("选一个形象", "skin")
        self.skin_row = QHBoxLayout()
        self.skin_row.setSpacing(10)
        self.skin_group = QButtonGroup(self)
        self.skin_group.setExclusive(True)
        self.skin_tiles = {}
        sw_ = QWidget()
        sw_.setLayout(self.skin_row)
        sa = QScrollArea()
        sa.setWidget(sw_)
        sa.setWidgetResizable(True)
        sa.setFixedHeight(160)
        sa.setFrameShape(QFrame.NoFrame)
        sa.setVerticalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        kc.lay.addWidget(sa)
        ir = QHBoxLayout()
        b_imp = QPushButton("导入 3D 模型…")
        b_imp.setProperty("kind", "primary")
        b_imp.setCursor(Qt.PointingHandCursor)
        b_imp.clicked.connect(self._import_model)
        ir.addWidget(b_imp)
        self.seg_face = Segmented([("0", "面朝前"), ("90", "转 90°"), ("180", "转 180°"), ("270", "转 270°")], "0")
        ir.addWidget(self.seg_face)
        self.seg_detail = Segmented([("600", "简约"), ("1100", "标准"), ("1500", "精细")], "1100")
        ir.addWidget(self.seg_detail)
        b_dir = QPushButton("打开形象文件夹")
        b_dir.setProperty("kind", "chip")
        b_dir.setCursor(Qt.PointingHandCursor)
        b_dir.clicked.connect(self._open_skin_dir)
        ir.addWidget(b_dir)
        ir.addStretch(1)
        kc.lay.addLayout(ir)
        h = QLabel("支持 .glb / .gltf / .vrm（VRoid）/ .obj / .stl / .ply，会自动转成像素风小方块拼的样子（游戏 mod 没法直接读 3D 文件）。"
                   "FBX 先用免费的 Blender 导出成 .glb。转出来是侧着或背对你，就换个“转 90°/180°”再导一次。"
                   "请只用你有权使用的模型；要公开分享，选 CC0 / CC-BY 许可的，并注明原作者。")
        h.setProperty("role", "hint")
        h.setWordWrap(True)
        kc.lay.addWidget(h)
        pg.add(kc)

        top = QHBoxLayout()
        top.setSpacing(18)
        pc = Card("预览", "preview")
        self.preview = FairyPreview()
        self.skin_preview = QLabel()
        self.skin_preview.setAlignment(Qt.AlignCenter)
        self.skin_preview.setMinimumSize(300, 360)
        self.preview_stack = QStackedWidget()
        self.preview_stack.addWidget(self.preview)
        self.preview_stack.addWidget(self.skin_preview)
        pc.lay.addWidget(self.preview_stack, 1)
        pc.setMinimumWidth(340)
        top.addWidget(pc, 0)

        cc = Card("配色（阿萤）", "palette")
        pr = QHBoxLayout()
        pr.setSpacing(8)
        for name in PALETTES:
            b = QPushButton(name)
            b.setProperty("kind", "chip")
            b.setCursor(Qt.PointingHandCursor)
            b.clicked.connect(lambda _=False, n=name: self._apply_palette(n))
            pr.addWidget(b)
        pr.addStretch(1)
        cc.lay.addLayout(pr)
        grid = QGridLayout()
        grid.setSpacing(4)
        self.swatches = {}
        for i, (key, label) in enumerate([("body", "身体"), ("wing", "翅膀"), ("accent", "衣裙"), ("hair", "头发"), ("light", "灯光")]):
            sw = Swatch([1, 1, 1], label)
            sw.changed.connect(lambda rgb, k=key: self._color_changed(k, rgb))
            grid.addWidget(sw, i // 3, i % 3)
            self.swatches[key] = sw
        cc.lay.addLayout(grid)
        cc.lay.addStretch(1)
        top.addWidget(cc, 1)
        tw = QWidget()
        tw.setLayout(top)
        pg.add(tw)

        sc = Card("体型与光", "form")
        self.s_scale = LabeledSlider(0.5, 2.0, 1.0, 0.05, "{:.2f}×")
        self.s_scale.changed.connect(lambda v: (self.preview.set(scale=v), self._game_set("Scale", round(v, 2))))
        sc.lay.addWidget(row("大小", self.s_scale, "1.00 = 默认，大约巴掌大"))
        self.s_wing = LabeledSlider(0.4, 1.6, 1.0, 0.05, "{:.2f}×")
        self.s_wing.changed.connect(lambda v: (self.preview.set(wing_amp=v), self._game_set("WingAmplitude", round(v, 2))))
        sc.lay.addWidget(row("扇翅幅度", self.s_wing, "觉得翅膀动得太小或太夸张就调这里"))
        self.s_light = LabeledSlider(0, 3000, 900, 50)
        self.s_light.changed.connect(lambda v: (self.preview.set(light=v), self._game_set("LightIntensity", int(v))))
        sc.lay.addWidget(row("灯光亮度", self.s_light, "0 = 不发光。暗处探索可以调亮，打 Boss 嫌晃眼就调暗"))
        pg.add(sc)
        pg.finish()
        return pg

    # ---------------------------------------------------------- 形象（皮肤）
    def _mod_dir(self):
        rd = self.store.runtime_dir()
        return rd.parent if rd else None

    def _reload_skins(self, select: str | None = None):
        while self.skin_row.count():
            it = self.skin_row.takeAt(0)
            if it.widget():
                self.skin_group.removeButton(it.widget())
                it.widget().deleteLater()
        self.skin_tiles = {}
        for sid, name, _ in skinlib.list_skins(self._mod_dir()):
            sk = skinlib.load(sid, self._mod_dir())
            pix = np_pixmap(skinlib.render(sk, 200, 30, bg=(26 / 255, 26 / 255, 31 / 255))) if sk else QPixmap()
            t = SkinTile(sid, name, pix)
            t.clicked.connect(lambda _=False, k=sid: self._choose_skin(k))
            self.skin_group.addButton(t)
            self.skin_row.addWidget(t)
            self.skin_tiles[sid] = t
        self.skin_row.addStretch(1)
        cur = select or self.game.get("Skin", "ayin")
        if cur not in self.skin_tiles:
            cur = "ayin"
        if cur in self.skin_tiles:
            self.skin_tiles[cur].setChecked(True)
        self._show_skin_preview(cur)

    def _show_skin_preview(self, sid):
        if sid == "ayin":
            self.preview_stack.setCurrentIndex(0)
            return
        sk = skinlib.load(sid, self._mod_dir())
        if not sk:
            self.preview_stack.setCurrentIndex(0)
            return
        self.skin_preview.setPixmap(np_pixmap(skinlib.render(sk, 340, 30, bg=(18 / 255, 18 / 255, 21 / 255))))
        self.preview_stack.setCurrentIndex(1)

    def _choose_skin(self, sid):
        self._game_set("Skin", sid)
        self._show_skin_preview(sid)
        name = self.skin_tiles[sid].name if sid in self.skin_tiles else sid
        self._set_status(f"形象换成「{name}」，游戏里 2 秒内生效")

    def _open_skin_dir(self):
        import os
        import subprocess

        md = self._mod_dir()
        d = (md / "runtime" / "skins") if md else None
        if not d:
            self._set_status("还没找到游戏目录，先在“关于”页确认游戏路径", warn=True)
            return
        d.mkdir(parents=True, exist_ok=True)
        if sys.platform == "win32":
            os.startfile(str(d))  # noqa: S606
        else:
            subprocess.Popen(["xdg-open", str(d)])  # noqa: S603,S607

    def _import_model(self, path: str | None = None):
        if not path:
            path, _ = QFileDialog.getOpenFileName(self, "选择 3D 模型", str(Path.home()),
                                                  "3D 模型 (*.glb *.gltf *.vrm *.obj *.stl *.ply *.fbx)")
        if not path:
            return
        md = self._mod_dir()
        if not md:
            self._set_status("还没找到游戏目录，导入的形象放不进游戏。先在“关于”页确认游戏路径", warn=True)
            return
        yaw = float(self.seg_face.value())
        budget = int(self.seg_detail.value())
        self._set_status("正在把模型转成小方块……（大模型可能要十几秒）")
        if not getattr(self, "_import_hooked", False):
            self.import_finished.connect(self._import_done)
            self._import_hooked = True

        def work():
            try:
                sk = skinlib.voxelize(Path(path), budget=budget, yaw_deg=yaw, name=Path(path).stem)
                d = md / "runtime" / "skins"
                d.mkdir(parents=True, exist_ok=True)
                sid = sk.id
                if sid in skinlib.BUILTIN:   # 别盖掉自带形象
                    sid = sk.id = sid + "_导入"
                (d / f"{sid}.skin").write_text(skinlib.dumps(sk, f"由 {Path(path).name} 转换（灵伴设置页）"), encoding="utf-8")
                res = ("ok", sid, f"导入好了：{sk.voxel_count} 个小方块、{len(sk.colors)} 种颜色，已经换上，游戏里 2 秒内生效")
            except skinlib.ImportErrorCN as e:
                res = ("err", None, str(e))
            except Exception as e:  # noqa: BLE001
                res = ("err", None, f"转换失败：{e}")
            self._import_result = res
            self.import_finished.emit()   # 跨线程信号，回到界面线程处理

        threading.Thread(target=work, daemon=True).start()

    def _import_done(self):
        kind, sid, msg = getattr(self, "_import_result", ("err", None, "未知错误"))
        if kind == "ok":
            self._reload_skins(select=sid)
            self._choose_skin(sid)
            self._set_status(msg)
        else:
            self._set_status(msg, warn=True)

    def _apply_palette(self, name):
        pal = PALETTES[name]
        for k, v in pal.items():
            self.swatches[k].set_rgb(v)
            self._color_changed(k, v, quiet=True)
        self._dirty()

    def _color_changed(self, key, rgb, quiet=False):
        self.preview.colors[key] = list(rgb)
        self.preview.update()

        if key in ("body", "wing", "accent"):
            self.plocal.setdefault("colors", {})[key] = list(rgb)
            if not quiet:
                self._dirty()
        elif key == "hair":
            self.game["HairColor"] = list(rgb)
        elif key == "light":
            self.game["LightColor"] = list(rgb)
        self._queue_game()

    # ---------------------------------------------------------- 声音
    def _page_voice(self):
        pg = Page("声音", "Voice", "她用什么声音说话。语音合成在 CPU 上跑，不抢游戏显卡。")
        c = Card("语音引擎", "engine")
        self.seg_tts = Segmented([("kokoro", "Kokoro 本地"), ("qwen3tts", "Qwen3-TTS 高音质"), ("sapi", "Windows 语音"), ("none", "静音")], "kokoro")
        self.seg_tts.changed.connect(lambda k: (self._dirty(), self._voice_vis()))
        c.lay.addWidget(row("引擎", self.seg_tts, "Kokoro：默认，CPU 就能跑。Qwen3-TTS：更自然，但要占 2~4GB 显存，显卡紧张时别开。"))
        self.cb_kokoro = QComboBox()
        self.cb_kokoro.setEditable(False)  # 只能选列表里有的，手填不存在的音色会卡住
        self.cb_kokoro.addItems(kokoro_voices())
        self.cb_kokoro.currentTextChanged.connect(lambda _: self._dirty_if_user())
        self.row_kokoro = row("Kokoro 音色", self.cb_kokoro, "中文女声，编号不连续（比如没有 zf_020），只能从列表里挑")
        c.lay.addWidget(self.row_kokoro)
        self.cb_qwen = QComboBox()
        self.cb_qwen.setEditable(True)
        self.cb_qwen.addItems(QWEN_SPEAKERS)
        self.cb_qwen.currentTextChanged.connect(lambda _: self._dirty_if_user())
        self.row_qwen = row("Qwen 音色", self.cb_qwen, "Vivian：明亮少女音；Serena：温柔少女音")
        c.lay.addWidget(self.row_qwen)
        self.s_speed = LabeledSlider(0.7, 1.5, 1.1, 0.02, "{:.2f}×")
        self.s_speed.changed.connect(lambda _: self._dirty_if_user())
        c.lay.addWidget(row("语速", self.s_speed))
        self.s_vol = LabeledSlider(0.2, 1.5, 1.0, 0.05, "{:.0%}")
        self.s_vol.changed.connect(lambda _: self._dirty_if_user())
        c.lay.addWidget(row("音量", self.s_vol))
        tr = QHBoxLayout()
        self.f_try = QLineEdit("哎哟喂，大侠你又被打趴下啦？本萤都替你疼。")
        tr.addWidget(self.f_try, 1)
        self.btn_try = QPushButton("▶ 试听")
        self.btn_try.setCursor(Qt.PointingHandCursor)
        self.btn_try.clicked.connect(self._try_voice)
        tr.addWidget(self.btn_try)
        tw = QWidget()
        tw.setLayout(tr)
        c.lay.addWidget(row("试听", tw, "第一次试听要加载语音模型，等几秒"))
        pg.add(c)
        pg.finish()
        return pg

    def _voice_vis(self):
        eng = self.seg_tts.value()
        self.row_kokoro.setVisible(eng == "kokoro")
        self.row_qwen.setVisible(eng == "qwen3tts")

    def _voice_cfg(self):
        voice = dict(self.pdata.get("voice", {}) or {})
        voice.update(kokoro_voice=self.cb_kokoro.currentText(), qwen_speaker=self.cb_qwen.currentText(),
                     speed=round(self.s_speed.value(), 2))
        tts = copy.deepcopy(self.store.get("tts", {}))
        tts["engine"] = self.seg_tts.value()
        tts["volume"] = round(self.s_vol.value(), 2)
        return tts, voice

    def _try_voice(self):
        tts_cfg, voice = self._voice_cfg()
        text = self.f_try.text().strip() or "你好呀"
        self.btn_try.setEnabled(False)
        self.btn_try.setText("加载中…")

        def work():
            msg = None
            try:
                import numpy as np
                import sounddevice as sd
                from .tts import build_tts, clean_for_speech

                key = (tts_cfg["engine"], voice.get("kokoro_voice"), voice.get("qwen_speaker"), voice.get("speed"))
                if getattr(self, "_tts_key", None) != key:
                    self._tts = build_tts(tts_cfg, voice)
                    self._tts_key = key
                audio, sr = self._tts.synth(clean_for_speech(text))
                if audio is not None and len(audio):
                    sd.play(np.asarray(audio, dtype=np.float32) * float(tts_cfg.get("volume", 1.0)), sr)
                    sd.wait()
            except Exception as e:  # noqa: BLE001
                msg = f"试听失败：{e}"
            QTimer.singleShot(0, self, lambda: self._try_done(msg))

        threading.Thread(target=work, daemon=True).start()

    def _try_done(self, msg):
        self.btn_try.setEnabled(True)
        self.btn_try.setText("▶ 试听")
        if msg:
            self._set_status(msg, warn=True)

    # ---------------------------------------------------------- 灵智
    def _page_mind(self):
        pg = Page("灵智", "Mind", "她用哪个大模型思考（本机或远程接口），以及有多爱说话。")
        c = Card("大模型", "model")
        self.seg_where = Segmented([("local", "本机（Ollama）"), ("remote", "远程 AI 接口")], "local")
        self.seg_where.changed.connect(lambda _: (self._dirty(), self._mind_vis()))
        c.lay.addWidget(row("用哪里的模型", self.seg_where,
                            "本机：不联网、不花钱，但要占显卡。远程：不占显卡、电脑配置低也能用，要联网，按用量付费（陪聊一晚通常几分钱）。"))

        mr = QHBoxLayout()
        self.cb_model = QComboBox()
        self.cb_model.setEditable(True)
        self.cb_model.setMinimumWidth(260)
        self.cb_model.currentTextChanged.connect(lambda _: self._dirty_if_user())
        mr.addWidget(self.cb_model, 1)
        ref = QPushButton("刷新列表")
        ref.clicked.connect(lambda: self._load_models(loud=True))
        mr.addWidget(ref)
        mw = QWidget()
        mw.setLayout(mr)
        self.row_local = row("模型", mw, "列表来自本机 Ollama。12GB 显卡边玩边聊：qwen3.5:4b 最稳；开了 DLSS 可以用 qwen3.5:9b，人设效果更好。")
        c.lay.addWidget(self.row_local)

        # ---- 远程
        self.cb_svc = QComboBox()
        for k, p in REMOTE_PRESETS.items():
            self.cb_svc.addItem(p["label"], k)
        self.cb_svc.currentIndexChanged.connect(lambda _: self._svc_changed())
        self.row_svc = row("服务商", self.cb_svc, "DeepSeek 便宜、中文好；“其他”可以填硅基流动、OpenRouter、Kimi、智谱等任何 OpenAI 兼容接口")
        c.lay.addWidget(self.row_svc)
        self.f_url = QLineEdit()
        self.f_url.textEdited.connect(lambda _: self._dirty())
        self.row_url = row("接口地址", self.f_url, "留空 = 用服务商默认地址；选“其他”时填服务商文档里的 base_url（一般以 /v1 结尾）")
        c.lay.addWidget(self.row_url)
        kr = QHBoxLayout()
        self.f_key = QLineEdit()
        self.f_key.setEchoMode(QLineEdit.Password)
        self.f_key.setPlaceholderText("sk-…")
        self.f_key.textEdited.connect(lambda _: self._dirty())
        kr.addWidget(self.f_key, 1)
        self.btn_eye = QPushButton("显示")
        self.btn_eye.clicked.connect(self._toggle_key)
        kr.addWidget(self.btn_eye)
        kw = QWidget()
        kw.setLayout(kr)
        self.row_key = row("API Key", kw, " ")
        self.lbl_keyurl = [l for l in self.row_key.findChildren(QLabel) if l.property("role") == "hint"][0]
        self.lbl_keyurl.setOpenExternalLinks(True)
        c.lay.addWidget(self.row_key)
        rr = QHBoxLayout()
        self.cb_rmodel = QComboBox()
        self.cb_rmodel.setEditable(True)
        self.cb_rmodel.setMinimumWidth(260)
        self.cb_rmodel.currentTextChanged.connect(lambda _: self._dirty_if_user())
        rr.addWidget(self.cb_rmodel, 1)
        rref = QPushButton("刷新列表")
        rref.clicked.connect(lambda: self._load_remote_models(loud=True))
        rr.addWidget(rref)
        self.btn_test = QPushButton("测试连接")
        self.btn_test.clicked.connect(self._test_remote)
        rr.addWidget(self.btn_test)
        rw = QWidget()
        rw.setLayout(rr)
        self.row_rmodel = row("模型", rw, "注意：用远程接口时，你说的话、游戏状态和“看一眼”的截图会发给这家服务商；API Key 只存在你电脑上的 config.local.toml 里。")
        c.lay.addWidget(self.row_rmodel)
        pg.add(c)

        c2 = Card("性子", "temper")
        self.t_banter = Toggle(True)
        self.t_banter.toggled.connect(lambda _: self._dirty_if_user())
        c2.lay.addWidget(row("主动吐槽", self.t_banter, "关掉后只有你跟她说话时她才开口"))
        self.s_chat = LabeledSlider(0, 1, 0.6, 0.05, "{:.0%}")
        self.s_chat.changed.connect(lambda _: self._dirty_if_user())
        c2.lay.addWidget(row("话痨程度", self.s_chat, "越高越爱接话：挨打、死亡、遇到 Boss 都会说两句"))
        self.s_gap = LabeledSlider(5, 120, 18, 1, "{:.0f} 秒")
        self.s_gap.changed.connect(lambda _: self._dirty_if_user())
        c2.lay.addWidget(row("最短间隔", self.s_gap, "两次主动发言之间至少隔多久"))
        self.s_roast = LabeledSlider(0, 1, 0.7, 0.05, "{:.0%}")
        self.s_roast.changed.connect(lambda _: self._dirty_if_user())
        c2.lay.addWidget(row("毒舌程度", self.s_roast, "低 = 温柔陪伴、多鼓励；高 = 嘴毒梗多（只损操作不损人）"))
        self.t_urgent = Toggle(True)
        self.t_urgent.toggled.connect(lambda _: self._dirty_if_user())
        c2.lay.addWidget(row("急事秒喊", self.t_urgent, "血快空、该喝药、体力见底时直接喊写好的短句，不等 AI 想（关掉就交给 AI 现编，慢一两秒）"))
        self.t_tips = Toggle(True)
        self.t_tips.toggled.connect(lambda _: self._dirty_if_user())
        c2.lay.addWidget(row("卡关递攻略", self.t_tips, "在同一个 Boss 手里死到第 3、6、10 次，自动查打法告诉你一个关键技巧"))
        self.t_web = Toggle(True)
        self.t_web.toggled.connect(lambda _: self._dirty_if_user())
        c2.lay.addWidget(row("联网查攻略", self.t_web, "只把搜索关键词发给搜索引擎"))
        pg.add(c2)

        c3 = Card("提醒与吐槽", "remind")
        self.t_events = {}
        for key, (label, hint, _events) in BANTER_GROUPS.items():
            t = Toggle(True)
            t.toggled.connect(lambda _: self._dirty_if_user())
            self.t_events[key] = t
            c3.lay.addWidget(row(label, t, hint))
        pg.add(c3)
        pg.finish()
        return pg

    def _load_models(self, loud=False):
        base = self.store.get("llm.base_url", "http://127.0.0.1:11434").rstrip("/")
        cur = self.cb_model.currentText() or self.store.get("llm.model", "")

        def work():
            names = []
            try:
                import httpx
                r = httpx.get(f"{base}/api/tags", timeout=3)
                names = sorted(m.get("name", "") for m in r.json().get("models", []))
            except Exception:  # noqa: BLE001
                pass
            QTimer.singleShot(0, self, lambda: self._models_done(names, cur, loud))

        threading.Thread(target=work, daemon=True).start()

    def _models_done(self, names, cur, loud=False):
        self._loading = True
        self.cb_model.clear()
        self.cb_model.addItems([n for n in names if n] or [cur])
        self.cb_model.setCurrentText(cur)
        self._loading = False
        if not names and loud:
            self._set_status("连不上 Ollama，模型列表没刷新（可以直接手动输入模型名）", warn=True)

    # ---- 远程 AI 接口
    def _svc_key(self) -> str:
        return self.cb_svc.currentData() or "deepseek"

    def _mind_vis(self):
        remote = self.seg_where.value() == "remote"
        self.row_local.setVisible(not remote)
        for w in (self.row_svc, self.row_url, self.row_key, self.row_rmodel):
            w.setVisible(remote)
        if remote:
            p = REMOTE_PRESETS[self._svc_key()]
            self.f_url.setPlaceholderText(p["base_url"] or "https://…/v1")
            env = p["key_env"]
            link = f"<a href='{p['key_url']}' style='color:{GOLD}'>去申请 Key</a>　" if p["key_url"] else ""
            self.lbl_keyurl.setText(f"{link}也可以不填这里，改设系统环境变量 {env}")

    def _svc_changed(self):
        if getattr(self, "_loading", False):
            return
        p = REMOTE_PRESETS[self._svc_key()]
        self._loading = True
        self.f_url.clear()   # 换服务商：地址回到默认
        self.cb_rmodel.clear()
        self.cb_rmodel.addItems(p["models"] or [""])
        self.cb_rmodel.setCurrentText(p["model"])
        self._loading = False
        self._mind_vis()
        self._dirty()

    def _toggle_key(self):
        show = self.f_key.echoMode() == QLineEdit.Password
        self.f_key.setEchoMode(QLineEdit.Normal if show else QLineEdit.Password)
        self.btn_eye.setText("隐藏" if show else "显示")

    def _remote_cfg(self) -> dict:
        cfg = dict(self.store.get("llm", {}) or {})
        cfg.update(provider=self._svc_key(), remote_base_url=self.f_url.text().strip(),
                   remote_model=self.cb_rmodel.currentText().strip(), api_key=self.f_key.text().strip())
        return cfg

    def _load_remote_models(self, loud=False):
        from .llm import resolve

        r = resolve(self._remote_cfg())
        cur = self.cb_rmodel.currentText()

        def work():
            names, err = [], None
            try:
                import httpx
                h = {"Authorization": f"Bearer {r['api_key']}"} if r["api_key"] else {}
                resp = httpx.get(f"{r['base']}/models", headers=h, timeout=8)
                resp.raise_for_status()
                names = sorted(m.get("id", "") for m in resp.json().get("data", []) if m.get("id"))
            except Exception as e:  # noqa: BLE001
                err = e.__class__.__name__
            QTimer.singleShot(0, self, lambda: self._remote_models_done(names, cur, loud, err))

        threading.Thread(target=work, daemon=True).start()

    def _remote_models_done(self, names, cur, loud, err):
        if names:
            self._loading = True
            self.cb_rmodel.clear()
            self.cb_rmodel.addItems(names)
            self.cb_rmodel.setCurrentText(cur)
            self._loading = False
        if loud:
            if names:
                self._set_status(f"拿到 {len(names)} 个模型")
            else:
                self._set_status(f"模型列表没拿到（{err or '服务商没提供列表'}），可以直接手动输入模型名", warn=True)

    def _test_remote(self):
        from .llm import LLM

        cfg = self._remote_cfg()
        self.btn_test.setEnabled(False)
        self.btn_test.setText("测试中…")

        def work():
            llm = LLM(cfg)
            msg = llm.check()
            if not msg:
                try:
                    reply = llm.complete([{"role": "user", "content": "用一句话打个招呼"}], max_tokens=30).strip()
                    msg = f"连上了 ✓ {llm.describe()}：{reply[:30]}"
                except Exception as e:  # noqa: BLE001
                    msg = f"连上了，但对话失败：{e}"
            QTimer.singleShot(0, self, lambda: self._test_done(msg))

        threading.Thread(target=work, daemon=True).start()

    def _test_done(self, msg):
        self.btn_test.setEnabled(True)
        self.btn_test.setText("测试连接")
        self._set_status(msg, warn="✓" not in msg)

    # ---------------------------------------------------------- 战斗与跟随
    def _page_combat(self):
        pg = Page("战斗与跟随", "Combat", "她平时飞在哪里、打架时怎么躲开你的视线。改动实时同步到游戏里。")
        c = Card("跟随", "follow")
        self.seg_mode = Segmented([("shoulder_right", "右肩"), ("shoulder_left", "左肩"), ("above", "头顶")], "shoulder_right")
        self.seg_mode.changed.connect(lambda k: self._game_set("Mode", k))
        c.lay.addWidget(row("位置", self.seg_mode, "游戏里也可以按 Ctrl+F10 切换"))
        self.s_side = LabeledSlider(30, 160, 70, 5, "{:.0f} cm")
        self.s_side.changed.connect(lambda v: self._game_set("SideOffset", int(v)))
        c.lay.addWidget(row("离你多远", self.s_side))
        self.s_height = LabeledSlider(40, 180, 85, 5, "{:.0f} cm")
        self.s_height.changed.connect(lambda v: self._game_set("HeightOffset", int(v)))
        c.lay.addWidget(row("飞多高", self.s_height))
        self.seg_idle = Segmented([("perch", "落在肩上"), ("orbit", "绕着你飞")], "perch")
        self.seg_idle.changed.connect(lambda k: self._game_set("IdleStyle", k))
        c.lay.addWidget(row("你站着不动时", self.seg_idle, "落在肩上：站 7 秒后落到你肩上收起翅膀歇着，一动就起飞，最不挡视线。"))
        pg.add(c)

        c2 = Card("战斗中", "in combat")
        self.seg_combat = Segmented([("dodge", "躲到一边"), ("hide", "隐身")], "dodge")
        self.seg_combat.changed.connect(lambda k: self._game_set("CombatBehavior", k))
        c2.lay.addWidget(row("战斗时", self.seg_combat, "躲到一边：飞到右上方、远离镜头、缩小变暗，还能继续吐槽。隐身：战斗结束几秒后再回来。"))
        pg.add(c2)

        c3 = Card("头顶字幕", "subtitle")
        self.t_bubble = Toggle(True)
        self.t_bubble.toggled.connect(lambda v: self._game_set("ShowBubble", v))
        c3.lay.addWidget(row("说话气泡", self.t_bubble))
        self.t_tag = Toggle(True)
        self.t_tag.toggled.connect(lambda v: self._game_set("ShowNameTag", v))
        c3.lay.addWidget(row("名字牌", self.t_tag))
        self.s_font = LabeledSlider(14, 32, 20, 1, "{:.0f} 号")
        self.s_font.changed.connect(lambda v: self._game_set("BubbleFontSize", int(v)))
        c3.lay.addWidget(row("字号", self.s_font, "4K 屏建议 24 号以上"))
        pg.add(c3)
        pg.finish()
        return pg

    # ---------------------------------------------------------- 按键
    def _page_keys(self):
        pg = Page("按键", "Keys", "点一下按钮，再按你想用的键。组合键（如 ctrl+alt+t）直接在输入框里改。")
        c = Card("说话", "talk")
        self.k_ptt = KeyCapture("`")
        self.k_ptt.changed.connect(lambda _: self._dirty())
        c.lay.addWidget(row("按住说话", self.k_ptt, "默认是 Esc 下面的 ` 键。鼠标侧键填 mouse_x1 / mouse_x2"))
        self.f_type = QLineEdit()
        self.f_type.textEdited.connect(lambda _: self._dirty())
        c.lay.addWidget(row("打字聊天", self.f_type))
        self.f_stop = QLineEdit()
        self.f_stop.textEdited.connect(lambda _: self._dirty())
        c.lay.addWidget(row("让她闭嘴", self.f_stop))
        self.f_banter = QLineEdit()
        self.f_banter.textEdited.connect(lambda _: self._dirty())
        c.lay.addWidget(row("吐槽开关", self.f_banter))
        self.f_look = QLineEdit()
        self.f_look.textEdited.connect(lambda _: self._dirty())
        c.lay.addWidget(row("看一眼屏幕", self.f_look, "截一张图给她看（图片不出你的电脑）。也可以直接说“你看这个”"))
        pg.add(c)
        c2 = Card("游戏内", "in game")
        for k, d in (("F10", "显示 / 隐藏精灵"), ("Ctrl + F10", "切换位置（右肩 / 左肩 / 头顶）"), ("Ctrl + Shift + F10", "写诊断日志")):
            v = QLabel(d)
            v.setProperty("role", "hint")
            kl = QLabel(k)
            kl.setStyleSheet(f"color: {GOLD}; font-family: Consolas, monospace;")
            w = QWidget()
            hl = QHBoxLayout(w)
            hl.setContentsMargins(0, 0, 0, 0)
            kl.setFixedWidth(170)
            hl.addWidget(kl)
            hl.addWidget(v, 1)
            c2.lay.addWidget(w)
        pg.add(c2)
        pg.finish()
        return pg

    # ---------------------------------------------------------- 关于
    def _page_about(self):
        pg = Page("关于", "About", "灵伴 SpiritPal：给《影之刃零》做的 AI 飞行陪伴精灵。")
        c = Card("说明", "notes")
        rd = self.store.runtime_dir()
        lines = [
            ("角色文件夹", str(PERSONA_DIR)),
            ("程序设置", str(APP_DIR / "config.local.toml")),
            ("游戏实时设置", str(rd / "settings.txt") if rd else "没找到游戏目录（在 config.toml 填 game_dir）"),
        ]
        for k, v in lines:
            l = QLabel(f"<span style='color:{MUTED}'>{k}</span><br><span style='color:{BONE}; font-family:Consolas'>{v}</span>")
            l.setTextInteractionFlags(Qt.TextSelectableByMouse)
            l.setWordWrap(True)
            c.lay.addWidget(l)
        note = QLabel("所有设置只保存“改过的部分”，原始文件不动；点底部“恢复默认”或删掉上面这些文件，就回到出厂设置。\n"
                      "默认角色“阿萤”为原创角色。自定义角色请只使用你有权使用的形象和声音。")
        note.setProperty("role", "hint")
        note.setWordWrap(True)
        c.lay.addWidget(note)
        pg.add(c)
        pg.finish()
        return pg

    # ---------------------------------------------------------- 数据 ↔ 界面
    def _load_into_ui(self):
        self._loading = True
        st, pd = self.store, self.pdata
        self._rebuild_persona_chips()
        self.f_name.setText(pd.get("name", ""))
        self.f_call.setText(pd.get("player_call", "大侠"))
        self.f_prompt.setPlainText((pd.get("system_prompt", "") or "").strip())
        self.f_avatar.setText((pd.get("avatar", {}) or {}).get("file", "avatar.svg"))
        cols = pd.get("colors", {}) or {}
        base = PALETTES["萤火"]
        for k in ("body", "wing", "accent"):
            v = cols.get(k, base[k])
            self.swatches[k].set_rgb(v)
            self.preview.colors[k] = list(v)
        for k, gk in (("hair", "HairColor"), ("light", "LightColor")):
            v = self.game.get(gk, GAME_DEFAULTS[gk])
            self.swatches[k].set_rgb(v)
            self.preview.colors[k] = list(v)
        g = self.game
        self.s_scale.set_value(g["Scale"])
        self.s_wing.set_value(g["WingAmplitude"])
        self.s_light.set_value(g["LightIntensity"])
        self.preview.set(scale=g["Scale"], wing_amp=g["WingAmplitude"], light=g["LightIntensity"])
        self.seg_mode.set_value(g["Mode"])
        self.s_side.set_value(g["SideOffset"])
        self.s_height.set_value(g["HeightOffset"])
        self.seg_combat.set_value(g["CombatBehavior"])
        self.seg_idle.set_value(g.get("IdleStyle", "perch"))
        self._reload_skins()
        self.t_bubble.setChecked(bool(g["ShowBubble"]))
        self.t_tag.setChecked(bool(g["ShowNameTag"]))
        self.s_font.set_value(g["BubbleFontSize"])

        voice = pd.get("voice", {}) or {}
        self.seg_tts.set_value(st.get("tts.engine", "kokoro"))
        self.cb_kokoro.setCurrentText(voice.get("kokoro_voice", "zf_001"))
        self.cb_qwen.setCurrentText(voice.get("qwen_speaker", "Vivian"))
        self.s_speed.set_value(voice.get("speed", 1.1))
        self.s_vol.set_value(st.get("tts.volume", 1.0))
        self._voice_vis()

        self.cb_model.clear()
        self.cb_model.addItem(st.get("llm.model", "qwen3.5:4b"))
        self.cb_model.setCurrentText(st.get("llm.model", "qwen3.5:4b"))
        prov = str(st.get("llm.provider", "ollama") or "ollama")
        if not is_remote(prov):
            self._local_provider = prov   # 切回本机时还原（ollama 或本机 openai 兼容服务）
        self.seg_where.set_value("remote" if is_remote(prov) else "local")
        svc = prov if prov in REMOTE_PRESETS else "deepseek"
        self.cb_svc.setCurrentIndex(max(0, self.cb_svc.findData(svc)))
        p = REMOTE_PRESETS[svc]
        self.f_url.setText(st.get("llm.remote_base_url", "") or "")
        self.f_key.setText(st.get("llm.api_key", "") or "")
        self.cb_rmodel.clear()
        self.cb_rmodel.addItems(p["models"] or [""])
        self.cb_rmodel.setCurrentText(st.get("llm.remote_model", "") or p["model"])
        self._mind_vis()
        self.t_banter.setChecked(bool(st.get("banter.enabled", True)))
        self.s_chat.set_value(st.get("banter.chattiness", 0.6))
        self.s_gap.set_value(st.get("banter.min_gap_seconds", 18))
        self.s_roast.set_value(st.get("banter.roast", 0.7))
        self.t_urgent.setChecked(bool(st.get("banter.quick_urgent", True)))
        off = set(st.get("banter.off", []) or [])
        for key, t in self.t_events.items():
            t.setChecked(not (set(BANTER_GROUPS[key][2]) & off))
        self.t_tips.setChecked(bool(st.get("banter.auto_tips", True)))
        self.t_web.setChecked(bool(st.get("guides.web_search", True)))

        hk = st.get("hotkeys", {}) or {}
        self.k_ptt.value = hk.get("push_to_talk", "`")
        self.k_ptt._refresh()
        self.f_type.setText(hk.get("type_chat", ""))
        self.f_stop.setText(hk.get("stop_talking", ""))
        self.f_banter.setText(hk.get("toggle_banter", ""))
        self.f_look.setText(hk.get("look", "ctrl+alt+v"))
        self._loading = False
        self._load_models()

    def _collect_persona(self):
        pl = self.plocal
        name = self.f_name.text().strip()
        if name:
            pl["name"] = name
        pl["player_call"] = self.f_call.text().strip() or "大侠"
        prompt = self.f_prompt.toPlainText().strip()
        if prompt and prompt != (self.pdata.get("system_prompt", "") or "").strip():
            pl["system_prompt"] = prompt
        if self.f_avatar.text():
            pl.setdefault("avatar", {})["file"] = self.f_avatar.text()
        _, voice = self._voice_cfg()
        pl.setdefault("voice", {}).update({k: voice[k] for k in ("kokoro_voice", "qwen_speaker", "speed")})

    def _collect_app(self):
        st = self.store
        st.set("persona.name", self.pkey)
        st.set("llm.model", self.cb_model.currentText().strip())
        if self.seg_where.value() == "remote":
            st.set("llm.provider", self._svc_key())
        else:
            st.set("llm.provider", getattr(self, "_local_provider", "ollama"))
        st.set("llm.remote_base_url", self.f_url.text().strip())
        st.set("llm.remote_model", self.cb_rmodel.currentText().strip())
        st.set("llm.api_key", self.f_key.text().strip())
        st.set("tts.engine", self.seg_tts.value())
        st.set("tts.volume", round(self.s_vol.value(), 2))
        st.set("banter.enabled", self.t_banter.isChecked())
        st.set("banter.chattiness", round(self.s_chat.value(), 2))
        st.set("banter.min_gap_seconds", int(self.s_gap.value()))
        st.set("banter.roast", round(self.s_roast.value(), 2))
        st.set("banter.quick_urgent", self.t_urgent.isChecked())
        st.set("banter.off", sorted(e for key, t in self.t_events.items() if not t.isChecked() for e in BANTER_GROUPS[key][2]))
        st.set("banter.auto_tips", self.t_tips.isChecked())
        st.set("guides.web_search", self.t_web.isChecked())
        st.set("hotkeys.push_to_talk", self.k_ptt.value)
        for k, f in (("type_chat", self.f_type), ("stop_talking", self.f_stop), ("toggle_banter", self.f_banter), ("look", self.f_look)):
            st.set(f"hotkeys.{k}", f.text().strip())

    # ---------------------------------------------------------- 游戏实时设置
    def _game_set(self, key, value):
        if getattr(self, "_loading", False):
            return
        self.game[key] = value
        self._queue_game()

    def _queue_game(self):
        if not getattr(self, "_loading", False):
            self._game_timer.start(250)

    def _write_game(self):
        cols = dict(self.pdata.get("colors", {}) or {})
        cols.update(self.plocal.get("colors", {}) or {})
        try:
            p = self.store.save_game(self.game, cols, self.f_name.text().strip() or None)
        except OSError as e:
            self._set_status(f"写入游戏设置失败：{e}", warn=True)
            return
        if p:
            if not self.restart_needed:
                self._set_status(f"已同步到游戏 · {time.strftime('%H:%M:%S')}")
        else:
            self._set_status("没找到游戏目录，游戏内设置没法同步（在 config.toml 填 game_dir）", warn=True)

    # ---------------------------------------------------------- 保存 / 恢复
    def _save(self):
        try:
            self._collect_persona()
            self._collect_app()
            self.store.save_persona_local(self.pkey, self.plocal)
            self.store.save_app()
            self._write_game()
        except Exception as e:  # noqa: BLE001
            self._set_status(f"保存失败：{e}", warn=True)
            return
        self.restart_needed = False
        if self.on_restart:
            self._set_status("已保存，正在重启陪伴程序…")
            QTimer.singleShot(300, self.on_restart)
        else:
            self._set_status("已保存 ✓  重启陪伴程序（start.bat）后，角色、声音、模型和按键的改动生效")

    def _reset(self):
        self.store.reset_persona(self.pkey)
        self.pdata, self.plocal = self.store.load_persona_data(self.pkey)
        self.game = dict(GAME_DEFAULTS)
        self._load_into_ui()
        self._write_game()
        self._dirty()
        self._set_status("已恢复默认外观和角色设置；点“保存”确认", warn=True)


def open_settings(on_restart=None) -> SettingsWindow:
    w = SettingsWindow(on_restart=on_restart)
    w.show()
    w.raise_()
    w.activateWindow()
    return w


def main():
    app = QApplication.instance() or QApplication(sys.argv)
    app.setApplicationName("灵伴设置")
    w = open_settings()
    if "--screenshot" in sys.argv:
        idx = sys.argv.index("--screenshot")
        out = sys.argv[idx + 1]
        page = int(sys.argv[idx + 2]) if len(sys.argv) > idx + 2 else 0
        w.nav.button(page).setChecked(True)
        w.stack.setCurrentIndex(page)

        def shot():
            img = w.grab()
            img.save(out)
            app.quit()
        QTimer.singleShot(900, shot)
    sys.exit(app.exec())


if __name__ == "__main__":
    main()
