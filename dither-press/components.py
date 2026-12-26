"""Standalone layouts and controls built on the suite's shared drawing code."""
import sys

from PyQt6 import sip
from PyQt6.QtCore import Qt, QSize
from PyQt6.QtGui import QFontDatabase, QPainter, QColor, QPen
from PyQt6.QtWidgets import (QApplication, QCheckBox, QHBoxLayout, QLabel,
                             QSlider, QStyle, QStyleOptionSlider, QVBoxLayout, QWidget)

from dumbass import tile, RISING, DOTS
from instruments import Frame, Key, art, bg, cream, dark, font, leaf, line, mint, poly
from pressdialog import PressDialog
from titlebar import TitleBar


def application():
    """Create one app for a standalone program, before constructing any widgets."""
    app = QApplication(sys.argv[:1])
    app.setStyle('Fusion')
    app.setStyleSheet("""
        QComboBox QAbstractItemView {background:#092c1a; color:#f4f1d9; border:1px solid #86ee76;
            selection-background-color:#86ee76; selection-color:#031c10;}
        QScrollBar {background:#031c10; width:10px; height:10px;}
        QScrollBar::handle {background:#216c41; min-height:20px; min-width:20px;}
        QScrollBar::add-line, QScrollBar::sub-line {width:0; height:0;}
    """)
    for name in ('archivo_black.ttf', 'plex_bold.ttf', 'plex_mono.ttf'):
        if QFontDatabase.addApplicationFont(str(art / name)) < 0:
            raise RuntimeError(f'Cannot load {art / name}')
    app.setFont(font(14))
    return app


def run(app, window, preview=None):
    """Run a standalone window, optionally saving one frame for the gallery."""
    window.show()
    try:
        if preview is None:
            return app.exec()
        app.processEvents()
        if not window.grab().save(str(preview)):
            raise OSError(f'Could not write {preview}')
        return 0
    finally:
        # Keep Qt alive until the top-level widget tree has been released.
        sip.delete(window)
        sip.delete(app)


def label(text, size=13, tint=mint, display=False):
    item = QLabel(text)
    item.setTextFormat(Qt.TextFormat.PlainText)
    item.setFont(font(size, True, display))
    item.setStyleSheet('color:' + tint)
    return item


class PressWindow(Frame):
    """Drop content in body. The masthead handles native move, resize and zoom."""
    def __init__(self, title, section=''):
        super().__init__()
        self.setWindowTitle(title)
        self.setMinimumSize(640, 420)
        self.resize(1000, 680)
        self.shell = QVBoxLayout(self)
        self.shell.setSpacing(0)
        self.head = QHBoxLayout()
        self.head.setSpacing(16)
        self.brandName = label(title, 19, cream, True)
        self.hud = label(section, 13, leaf)
        self.clock = label('', 13, cream)
        self.head.addWidget(self.brandName)
        self.head.addStretch()
        self.head.addWidget(self.hud)
        self.head.addWidget(self.clock)
        self.shell.addLayout(self.head)
        self.shell.addSpacing(40)
        self.body = QVBoxLayout()
        self.body.setSpacing(14)
        self.shell.addLayout(self.body, 1)
        self.shell.addSpacing(42)
        self.footer = QHBoxLayout()
        self.status = label('')
        self.footer.addWidget(self.status)
        self.footer.addStretch()
        self.shell.addLayout(self.footer)
        self.bar = TitleBar(self)
        self._align()

    def _align(self):
        # Match the title bar's drag surface and clear the printed strokes.
        pad = max(22, min(110, self.width() // 18))
        self.shell.setContentsMargins(pad, 16, pad, 20)
        self.head.setContentsMargins(max(0, 85 - pad), 0, 0, 0)

    def resizeEvent(self, event):
        self._align()
        super().resizeEvent(event)


class PressPanel(QWidget):
    """One continuous outline for a group of controls."""
    def __init__(self, title):
        super().__init__()
        box = QVBoxLayout(self)
        box.setContentsMargins(18, 15, 18, 17)
        box.setSpacing(14)
        self.heading = QHBoxLayout()
        self.heading.addWidget(label(title, 13, leaf))
        self.heading.addStretch()
        box.addLayout(self.heading)
        self.body = QVBoxLayout()
        self.body.setSpacing(10)
        box.addLayout(self.body, 1)

    def paintEvent(self, event):
        p = QPainter(self)
        w, h = self.width() - 1, self.height() - 1
        p.setBrush(QColor(dark))
        p.setPen(QColor(line))
        p.drawPolygon(poly([(0, 0), (w-14, 0), (w, 14), (w, h), (14, h), (0, h-14)]))
        p.fillRect(0, 0, 30, 2, QColor(mint))
        p.fillRect(w-30, h-1, 30, 2, QColor(mint))
        for i in range(min(14, w // 12)):
            p.drawTiledPixmap(w-22-i*8, 1, 8, 6, tile(RISING, 6-i//3, leaf))
        p.end()


class PressToggle(QCheckBox):
    """A two-state check box with a full-width click target."""
    def __init__(self, text, checked=False):
        super().__init__(text)
        self.setChecked(checked)
        self.setFont(font(14, True))
        self.setCursor(Qt.CursorShape.PointingHandCursor)

    def sizeHint(self):
        return QSize(self.fontMetrics().horizontalAdvance(self.text()) + 78, 40)

    def hitButton(self, pos):
        return self.rect().contains(pos)

    def paintEvent(self, event):
        p = QPainter(self)
        active = self.isChecked()
        ink = cream if self.isDown() else leaf if active else mint
        if not self.isEnabled():
            ink = '#628b70'
        p.setPen(QColor(leaf if self.hasFocus() else mint if self.underMouse() else line))
        p.setBrush(QColor(bg))
        w, h = self.width()-1, self.height()-1
        p.drawPolygon(poly([(0, 0), (w-9, 0), (w, 9), (w, h), (0, h)]))
        p.setPen(QColor(ink))
        p.drawText(12, 0, w-65, h, Qt.AlignmentFlag.AlignVCenter, self.text())
        x, y = w-49, (h-18)//2
        p.drawRect(x, y, 36, 18)
        p.drawTiledPixmap(x+1, y+1, 35, 17, tile(DOTS, 2, line))
        p.fillRect(x+(19 if active else 2), y+2, 16, 15, QColor(ink))
        if self.hasFocus():
            p.fillRect(0, 1, 4, h-1, QColor(leaf))
        p.end()


class StepSlider(QSlider):
    """Horizontal integer control. Native Qt handles dragging, keys and wheel."""
    def __init__(self, name, minimum=0, maximum=8, value=4):
        super().__init__(Qt.Orientation.Horizontal)
        self.setAccessibleName(name)
        self.setRange(minimum, maximum)
        self.setPageStep(1)
        self.setValue(value)
        self.setMinimumHeight(36)
        self.setStyleSheet("""
            QSlider::groove:horizontal {height:10px; background:#031c10; border:1px solid #216c41;}
            QSlider::sub-page:horizontal {background:#216c41;}
            QSlider::handle:horizontal {width:14px; margin:-8px 0; background:#abcbab; border:2px solid #031c10;}
            QSlider::handle:horizontal:hover, QSlider::handle:horizontal:focus {background:#86ee76;}
            QSlider::handle:horizontal:pressed {background:#f4f1d9;}
            QSlider::handle:horizontal:disabled {background:#628b70;}
        """)

    def paintEvent(self, event):
        super().paintEvent(event)
        p = QPainter(self)
        # Overlay the rail only. Keep the handle and its hit box under Qt control.
        opt = QStyleOptionSlider()
        self.initStyleOption(opt)
        def rect(part):
            return self.style().subControlRect(QStyle.ComplexControl.CC_Slider, opt, part, self)
        handle = rect(QStyle.SubControl.SC_SliderHandle)
        rail = rect(QStyle.SubControl.SC_SliderGroove).adjusted(1, 1, -1, -1)
        if opt.upsideDown:
            rail.setLeft(handle.right()+1)
        else:
            rail.setRight(handle.left()-1)
        if rail.isValid():
            p.drawTiledPixmap(rail, tile(RISING, 4, leaf if self.isEnabled() else mint))
        if self.hasFocus():
            p.setPen(QPen(QColor(leaf)))
            p.drawRect(handle.adjusted(-1, -1, 0, 0))
        p.end()


class Confirm(PressDialog):
    """The caller performs the action only when exec() returns Accepted."""
    def __init__(self, parent, title, detail, action, icon='verify', warning=False):
        super().__init__(parent, warning=warning)
        self.setWindowTitle(title)
        self.setMinimumWidth(420)
        box = QVBoxLayout(self)
        box.setContentsMargins(26, 28, 26, 24)
        box.setSpacing(18)
        for text, size, display in ((title, 24, True), (detail, 15, False)):
            item = label(text, size, cream, display)
            item.setWordWrap(True)
            box.addWidget(item)
        row = QHBoxLayout()
        self.cancel = Key('CANCEL', self.reject, 'close')
        self.confirm = Key(action, self.accept, icon)
        row.addWidget(self.cancel)
        row.addWidget(self.confirm)
        box.addLayout(row)
        self.cancel.setFocus()
