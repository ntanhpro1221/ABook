"""Render the Python Qt startup surface without starting a host or model."""
import json
import os
from pathlib import Path

os.environ.setdefault('QT_QPA_PLATFORM', 'offscreen')
from PySide6.QtCore import QCoreApplication, QEvent
from PySide6.QtGui import QColor
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QApplication, QWidget

from abook.startup import StartupCover
from abook.startup_brand import ICON_BACKGROUND

ROOT = Path(__file__).resolve().parents[1]


def test_python_qt_startup_renders_the_icon_background_and_fades():
    app = QApplication.instance() or QApplication([])
    window = QWidget()
    window.setGeometry(-10000, -10000, 360, 480)
    cover = StartupCover(window)
    window.show()
    app.processEvents()
    brand = json.loads((ROOT / 'ui_design/tokens.json').read_text(encoding='utf-8'))['brand']
    assert ICON_BACKGROUND == brand['iconBackground']
    assert cover.grab().toImage().pixelColor(0, 0) == QColor(ICON_BACKGROUND)
    assert cover.effect.opacity() == 1
    window.resize(400, 500)
    app.processEvents()
    assert cover.size() == window.size()
    cover.finish()
    QTest.qWait(50)
    assert 0 < cover.effect.opacity() < 1
    QTest.qWait(350)
    QCoreApplication.sendPostedEvents(None, QEvent.Type.DeferredDelete)
    assert window.findChild(QWidget, 'startupCover') is None
    cover.finish()  # A later WebEngine loadFinished must not restart the retired cover.
    window.close()


def test_webengine_blank_page_uses_the_generated_brand_color():
    source = (ROOT / 'abook/desktop.py').read_text(encoding='utf-8')
    assert 'page.setBackgroundColor(QColor(ICON_BACKGROUND))' in source
    assert 'StartupCover(self)' in source
