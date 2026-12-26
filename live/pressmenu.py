"""Printed popup frame. Qt owns action layout, keyboard focus and scrolling."""
from PyQt6.QtCore import Qt, QTimer, QElapsedTimer
from PyQt6.QtGui import QColor, QPainter, QPixmap, QRegion
from PyQt6.QtWidgets import QMenu

from dumbass import gradient, FALLING
from instruments import reduced_motion, art, bg, cream, dark, drawicon, font, leaf, line, poly


class PressMenu(QMenu):
    def __init__(self, parent, title, symbol='folder'):
        super().__init__(parent)
        self.setTitle(title)
        self.setAccessibleName(title)
        self.symbol = symbol
        self.mast = gradient(90,43,bg,FALLING)
        self.track = QPixmap(str(art/'press_track.png'))
        self.setMinimumWidth(304)
        self.setFont(font(14,True))
        self.setStyleSheet(f"""
            QMenu {{
                background: {bg}; color: {cream}; border: 0;
                padding: 52px 10px 15px 10px;
            }}
            QMenu::item {{padding: 7px 16px 7px 24px;}}
            QMenu::icon {{padding-left: 15px;}}
            QMenu::item:selected {{background: #155835; color: {cream};}}
            QMenu::item:disabled {{color: #70977c;}}
            QMenu::separator {{height: 1px; background: {line}; margin: 4px 0;}}
        """)
        self.elapsed = QElapsedTimer()
        self.timer = QTimer(self)
        self.timer.timeout.connect(self.update)
        self.aboutToShow.connect(self.startPrint)
        self.aboutToHide.connect(self.timer.stop)

    def startPrint(self):
        self.elapsed.start()
        if not reduced_motion():self.timer.start(16)

    def resizeEvent(self, event):
        super().resizeEvent(event)
        w,h = self.width(),self.height()
        outline = poly([(0,0),(w-16,0),(w,16),(w,h),(10,h),(0,h-10)])
        self.setMask(QRegion(outline.toPolygon()))

    def paintEvent(self, event):
        super().paintEvent(event)
        p = QPainter(self)
        w,h = self.width(), self.height()
        p.fillRect(0,0,w,43,QColor(leaf))
        p.drawPixmap(w-90,0,90,43,self.mast)
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(QColor(leaf))
        p.drawPolygon(poly([(w-91,0),(w-47,0),(w-88,43),(w-91,43)]))
        p.setBrush(QColor(dark))
        p.drawPolygon(poly([(0,0),(54,0),(39,43),(0,43)]))
        drawicon(p,self.symbol,11,10,22,leaf)
        p.setPen(QColor(bg))
        p.setFont(font(15,True))
        title = p.fontMetrics().elidedText(self.title(),Qt.TextElideMode.ElideMiddle,w-148)
        p.drawText(56,0,w-148,43,Qt.AlignmentFlag.AlignVCenter,title)

        p.setPen(QColor(line))
        p.drawLine(41,52,41,h-16)
        p.drawLine(14,h-8,w-15,h-8)
        p.drawTiledPixmap(w-92,h-12,80,8,self.track)
        p.setPen(QColor(leaf))
        p.drawPolyline(poly([(0,h-11),(10,h-1),(w-1,h-1),(w-1,16),(w-17,0),(0,0),(0,h-11)]))
        active = self.activeAction()
        if active and active.isEnabled():
            r = self.actionGeometry(active)
            p.fillRect(r.left(),r.top(),3,r.height(),QColor(leaf))
            p.drawLine(r.right()-13,r.bottom(),r.right(),r.bottom())

        phase = 1 if reduced_motion() else self.elapsed.elapsed()/210
        if phase < 1:
            edge = int((w+30)*phase*(2-phase))-30
            for y in range(2,43,4):
                for i in range(7):
                    size = 1+i//3
                    p.fillRect(edge+i*4+(y//4%2)*2,y,size,size,QColor(cream))
        else:
            self.timer.stop()
        p.end()
