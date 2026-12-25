"""A framed press sheet for temporary controls."""
from PyQt6.QtCore import Qt
from PyQt6.QtGui import QColor, QPainter, QPen, QPixmap
from PyQt6.QtWidgets import QDialog
from instruments import art, bg, leaf, line, poly, screenprint


class PressDialog(QDialog):
    def __init__(self, parent, warning=False):
        super().__init__(parent, Qt.WindowType.FramelessWindowHint)
        self.warning = warning
        self.dots = screenprint(198,72,'#ff9281' if warning else leaf)
        self.track = QPixmap(str(art / 'press_track.png'))

    def paintEvent(self, event):
        p = QPainter(self)
        w, h = self.width(), self.height()
        paper, ink, tint = ('#260e0e', '#ff9281', '#883b37') if self.warning else (bg, leaf, line)
        p.fillRect(self.rect(), QColor(paper))
        p.setOpacity(.4)
        p.drawPixmap(w-198,0,self.dots)
        p.setOpacity(.24)
        p.save()
        p.translate(0,h)
        p.rotate(180)
        p.drawPixmap(-198,0,self.dots)
        p.restore()
        p.setOpacity(1)
        p.setPen(QPen(QColor(tint)))
        p.drawRect(0, 0, w-1, h-1)
        if not self.warning:
            p.drawTiledPixmap(w-12, 0, 11, h, self.track)
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(QColor(ink))
        p.drawPolygon(poly([(0,0), (w*.42,0), (w*.42-7,7), (0,7)]))
        for x in range(5):
            n = w - 24 - x*10
            p.drawPolygon(poly([(n-9,15), (n-3,4), (n+3,4), (n-3,15)]))
        for x in (0, w-19):
            p.fillRect(x, h-3, 19, 3, QColor(ink))
            p.fillRect(0 if not x else w-3, h-19, 3, 19, QColor(ink))
        p.end()
