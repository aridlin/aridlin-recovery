"""Rotating orthographic Earth with coastline data from Natural Earth (public domain).
The only runtime dependency is PyQt6. See tools/make_globe.py for the projection.
"""
from instruments import reduced_motion
from functools import lru_cache
from math import cos, sin, radians, pi
from pathlib import Path
import struct
import zlib

from PyQt6.QtCore import QElapsedTimer, QTimer, QSize, Qt, QRectF, QPointF
from PyQt6.QtGui import QImage, QColor, QPainter, QPen, QPainterPath, QPolygonF
from PyQt6.QtWidgets import QWidget

BG = '#031c10'
PALETTE = [BG, '#062918', '#103f24', '#176138', '#358651', '#5bc668', '#86ee76']
BRIGHT = '#86ee76'
PAPER = '#f4f1d9'
R = 200
SIZE = 500
FPS = 16


@lru_cache(maxsize=1)
def _load():
    with Path(__file__).with_suffix('.bin').open('rb') as f:
        side, count, tilt, roll, start = struct.unpack('<5H',f.read(10))
        def record():
            return f.read(int.from_bytes(f.read(4),'little'))
        def layer():
            raw = zlib.decompress(record())
            image = QImage(raw,side,side,QImage.Format.Format_Indexed8)
            image.setColorTable([QColor(c).rgba() for c in PALETTE]+[0])
            return image.convertToFormat(QImage.Format.Format_ARGB32_Premultiplied)
        land,sea = layer(),layer()
        return (side,radians(tilt),radians(roll),radians(start),
                land,sea,[record() for _ in range(count)])


def _track(painter, t, front):
    """Draw the far half of the orbit before Earth's surface occludes it."""
    painter.save()
    painter.rotate(-26)
    rect = QRectF(-256,-74,512,148)
    if front:
        painter.setPen(QPen(QColor(3,28,16,176),3.0))
        painter.drawArc(rect,180*16,180*16)
    painter.setPen(QPen(QColor('#99da92' if front else '#35774d'),1.05))
    painter.drawArc(rect, (180 if front else 0)*16,180*16)
    phase = (211+t*13.8) % 360
    for i in range(10):
        a = (phase-i*1.9)%360
        if front == (a>=180):
            color = QColor(BRIGHT)
            color.setAlpha(255-i*23)
            painter.setPen(QPen(color,2.1))
            painter.drawArc(rect,int((a-1.9)*16),31)
    if front == (phase>=180):
        x,y = 256*cos(radians(phase)),-74*sin(radians(phase))
        painter.setBrush(QColor(BG))
        painter.setPen(QPen(QColor(BRIGHT),1.2))
        painter.drawEllipse(QPointF(x,y),6,6)
        painter.setPen(Qt.PenStyle.NoPen)
        painter.setBrush(QColor(PAPER))
        painter.drawEllipse(QPointF(x,y),3.1,3.1)
    painter.restore()


def _graticule(p, tilt, roll, yaw):
    p.save()
    p.rotate(roll*180/pi)
    ct,st = cos(tilt),sin(tilt)
    grid = QPainterPath()
    def vertex(x,y,z,joined):
        if z*ct+y*st<0:
            return False
        (grid.lineTo if joined else grid.moveTo)(R*x,R*(z*st-y*ct))
        return True
    for lat in range(-75,76,15):
        y,r = sin(radians(lat)),cos(radians(lat))
        joined = False
        for a in range(0,361,4):
            joined = vertex(r*sin(radians(a)), y, r*cos(radians(a)), joined)
    for lon in range(0,360,15):
        a = radians(lon)-yaw
        x,z = sin(a),cos(a)
        joined = False
        for b in range(-90,91,4):
            r = cos(radians(b))
            joined = vertex(r*x,sin(radians(b)),r*z,joined)
        vertex(0,1,0,joined)
    p.setPen(QPen(QColor(85,183,108,124),.80))
    p.drawPath(grid)
    p.restore()


def _ring(p):
    p.save()
    p.setPen(QPen(QColor('#4ea463'),1.3))
    p.drawEllipse(QPointF(),R,R)
    p.setPen(QPen(QColor('#185b38'),1))
    p.drawEllipse(QPointF(),R+9,R+9)
    for i in range(120):
        major = i%5==0
        p.setPen(QPen(QColor('#6fbe76' if major else '#216c41'), 1.4 if major else .9))
        p.drawLine(0,-213,0,-220 if major else -216)
        if i%30==0:
            p.setPen(Qt.PenStyle.NoPen)
            p.setBrush(QColor(BRIGHT))
            p.drawPolygon(QPolygonF([QPointF(-5,-233),QPointF(5,-233),QPointF(0,-225)]))
            p.setBrush(Qt.BrushStyle.NoBrush)
        p.rotate(3)
    p.setPen(QPen(QColor(BRIGHT),2))
    for angle,length in [(39,17),(58,2),(62,2),(213,8),(223,22)]:
        p.drawArc(QRectF(-209,-209,418,418),angle*16,length*16)
    p.restore()


class Globe(QWidget):
    """Independent, resizable, noninteractive animated globe."""
    def __init__(self,parent=None):
        super().__init__(parent)
        self.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents)
        self._data = _load()
        self._time = QElapsedTimer()
        self._time.start()
        self._timer = QTimer(self)
        self._timer.setInterval(round(1000/FPS))
        self._timer.setTimerType(Qt.TimerType.PreciseTimer)
        self._timer.timeout.connect(self.update)

    def sizeHint(self):
        return QSize(480,480)

    def showEvent(self,event):
        super().showEvent(event)
        self.updateMotion()

    def updateMotion(self):
        if reduced_motion() or not self.isVisible():
            self._timer.stop()
        else:
            self._timer.start()
        self.update()

    def hideEvent(self,event):
        self._timer.stop()
        super().hideEvent(event)

    def paintEvent(self,event):
        t = 0 if reduced_motion() else self._time.elapsed()/1000
        side,tilt,roll,start,land,sea,frames = self._data
        frame = int(t*FPS)%len(frames)
        raw = zlib.decompress(frames[frame])
        # Masks are tightly packed, with no end-of-row padding.
        mask = QImage(raw, side,side,side//8,QImage.Format.Format_Mono)
        mask.setColorTable([0,0xffffffff])
        face = land.copy()
        p = QPainter(face)
        p.setCompositionMode(QPainter.CompositionMode.CompositionMode_DestinationIn)
        p.drawImage(0,0,mask)
        p.end()

        p = QPainter(self)
        p.fillRect(self.rect(),QColor(BG))
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        p.setRenderHint(QPainter.RenderHint.SmoothPixmapTransform)
        scale = min(self.width(),self.height())/SIZE
        p.translate(self.width()/2,self.height()/2)
        p.scale(scale,scale)
        _track(p,t,False)
        p.drawImage(-R,-R,sea)
        p.drawImage(-R,-R,face)
        _graticule(p,tilt,roll,start-2*pi*frame/len(frames))
        _ring(p)
        _track(p,t,True)
        p.end()
