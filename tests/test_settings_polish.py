"""#49：设置页滚轮只滚页面，不改滑块和下拉框的值；名字叫“零伴”；主色不用大红。"""
import os
import pathlib
import sys

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
ROOT = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "companion"))
from PySide6.QtCore import QPoint, QPointF, Qt  # noqa: E402
from PySide6.QtGui import QWheelEvent  # noqa: E402
from PySide6.QtWidgets import QApplication, QComboBox, QSlider  # noqa: E402


def test_wheel_scrolls_page_not_values():
    app = QApplication.instance() or QApplication([])
    from spiritpal import settings_ui as ui
    w = ui.SettingsWindow()
    assert not [s for s in w.findChildren(QSlider) if not isinstance(s, ui.NoWheelSlider)]
    assert not [c for c in w.findChildren(QComboBox) if not isinstance(c, ui.NoWheelCombo)]
    s = w.findChildren(QSlider)[0]
    v = s.value()
    e = QWheelEvent(QPointF(5, 5), QPointF(5, 5), QPoint(0, 0), QPoint(0, 120), Qt.NoButton, Qt.NoModifier,
                    Qt.NoScrollPhase, False)
    app.sendEvent(s, e)
    assert s.value() == v and not e.isAccepted()      # 没吃掉：交给外面的页面去滚
    assert "零" in w.windowTitle()
    assert ui.RED.lower() not in ("#c41e2a", "#e0353c")
    w.close()


if __name__ == "__main__":
    test_wheel_scrolls_page_not_values()
    print("test_settings_polish OK")
