"""Shared startup surface for the Python Qt entrypoints."""
from pathlib import Path

from PySide6.QtCore import QEasingCurve, QEvent, QPropertyAnimation, QRectF, Qt
from PySide6.QtGui import QColor, QPainter, QPalette, QPixmap
from PySide6.QtSvg import QSvgRenderer
from PySide6.QtWidgets import QGraphicsOpacityEffect, QLabel, QVBoxLayout, QWidget

from .startup_brand import ICON_BACKGROUND, STARTUP_FADE_MS


class StartupCover(QWidget):
    def __init__(self, window: QWidget) -> None:
        super().__init__(window)
        self.setObjectName("startupCover")
        self.setAutoFillBackground(True)
        palette = self.palette()
        palette.setColor(QPalette.ColorRole.Window, QColor(ICON_BACKGROUND))
        self.setPalette(palette)
        self.setGeometry(window.rect())
        window.installEventFilter(self)
        layout = QVBoxLayout(self)
        label = QLabel(self)
        ratio = window.devicePixelRatioF()
        pixmap = QPixmap(round(320 * ratio), round(320 * ratio))
        pixmap.setDevicePixelRatio(ratio)
        pixmap.fill(Qt.GlobalColor.transparent)
        painter = QPainter(pixmap)
        QSvgRenderer(str(Path(__file__).parent / 'assets/icon/glyph.svg')).render(painter, QRectF(0, 0, 320, 320))
        painter.end()
        label.setPixmap(pixmap)
        label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        layout.addWidget(label)
        self.effect = QGraphicsOpacityEffect(self)
        self.effect.setOpacity(1)
        self.setGraphicsEffect(self.effect)
        self.animation = QPropertyAnimation(self.effect, b"opacity", self)
        self.animation.setDuration(STARTUP_FADE_MS)
        self.animation.setStartValue(1.0)
        self.animation.setEndValue(0.0)
        self.animation.setEasingCurve(QEasingCurve.Type.OutCubic)
        self.animation.finished.connect(self.deleteLater)
        self._finishing = False
        self.show()
        self.raise_()

    def eventFilter(self, watched, event):  # noqa: N802
        if watched is self.parentWidget() and event.type() == QEvent.Type.Resize:
            self.setGeometry(watched.rect())
        return super().eventFilter(watched, event)

    def finish(self) -> None:
        if self._finishing:
            return
        self._finishing = True
        self.animation.start()
