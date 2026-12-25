"""Small native Qt controls. All decoration is local vector geometry or Aridlin art."""
from PyQt6.QtCore import Qt, QRectF, QPointF, QTimer, QSize, QElapsedTimer
from PyQt6.QtGui import QPainter,QColor,QPolygonF,QPen,QFont,QPixmap
from PyQt6.QtWidgets import QPushButton,QWidget,QSizePolicy
from pathlib import Path
art=Path(__file__).parent/'art'
if not art.exists():art=art.parent.parent/'art'
bg='#031c10'; dark='#092c1a'; leaf='#86ee76'; cream='#f4f1d9'; mint='#abcbab'; line='#216c41'
def font(size,bold=False,display=False):
    f=QFont('Archivo Black' if display else 'IBM Plex Mono')
    f.setBold(bold and not display); f.setPixelSize(size)
    if display: f.setLetterSpacing(QFont.SpacingType.AbsoluteSpacing,-size*.045)
    return f
def poly(points):return QPolygonF([QPointF(x,y) for x,y in points])
def drawicon(p,kind,x,y,s,c):
    p.save();p.setRenderHint(QPainter.RenderHint.Antialiasing);p.translate(x,y);p.scale(s/24,s/24)
    p.setPen(QPen(QColor(c),1.7,Qt.PenStyle.SolidLine,Qt.PenCapStyle.SquareCap,Qt.PenJoinStyle.MiterJoin))
    def path(*coords):p.drawPolyline(poly(list(zip(coords[::2],coords[1::2]))))
    def ring(x,y,r):p.drawEllipse(QPointF(x,y),r,r)
    if kind=='disk':
        path(2,15,5,4,19,4,22,15,22,20,2,20,2,15,22,15);path(6,18,8,18);path(15,9,16,10,19,7)
    if kind=='folder':
        path(2,19,2,4,10,4,13,7,21,7,21,10);path(2,19,5,10,23,10,20,19,2,19)
    if kind=='chip':
        p.drawRect(5,5,14,14);p.drawRect(9,9,6,6)
        for i in [8,12,16]:
            path(i,2,i,5);path(i,19,i,22);path(2,i,5,i);path(19,i,22,i)
    if kind=='net':
        for a,b in [(4,16),(19,16),(12,5)]:ring(a,b,3)
        path(6,13,10,8);path(14,8,17,13);path(8,16,15,16)
    if kind=='win':
        for a in [3,14]:
            for b in [3,14]:p.drawRect(a,b,7,7)
    if kind=='rook':
        path(4,21,4,18,6,16,7,10,4,8,4,3,7,3,7,6,10,6,10,3,14,3,14,6,17,6,17,3,20,3,20,8,17,10,18,16,20,18,20,21,4,21);path(7,10,17,10);path(6,16,18,16)
    if kind=='power':
        p.drawArc(QRectF(3,3,18,18),122*16,296*16);path(12,1,12,11)
    if kind=='kalwer':path(3,3,3,21);path(17,3,7,12,17,21);path(17,8,21,12,17,16)
    if kind=='back':path(10,4,2,12,10,20);path(2,12,22,12)
    if kind=='play':path(6,3,20,12,6,21,6,3)
    if kind=='reload':p.drawArc(QRectF(3,3,18,18),12*16,290*16);path(17,4,21,10,23,4)
    if kind=='verify':path(12,2,21,6,20,15,12,22,4,15,3,6,12,2);path(8,12,11,15,16,9)
    p.restore()

class Key(QPushButton):
    def __init__(self,title,act,icon='',number='',primary=False,mini=False):
        super().__init__(title)
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        self.iconName=icon;self.number=number;self.primary=primary;self.mini=mini
        self.setSizePolicy(QSizePolicy.Policy.Expanding,QSizePolicy.Policy.Expanding if number else QSizePolicy.Policy.Fixed)
        self.setMinimumHeight(36 if mini else 44)
        if number:self.setMaximumHeight(84)
        self.clicked.connect(lambda:act())
        self.hatch=QPixmap(str(art/'press_tab.png'))
    def sizeHint(self):
        return QSize(94 if self.mini else 160,38 if self.mini else (64 if self.number else 49))
    def enterEvent(self,e):super().enterEvent(e);self.update()
    def leaveEvent(self,e):super().leaveEvent(e);self.update()
    def paintEvent(self,e):
        p=QPainter(self)
        w,h=self.width(),self.height()
        z=min(18,h//4); active=self.underMouse() or self.hasFocus()
        high=self.primary or active
        tint=(cream if self.isDown() or (self.primary and active) else leaf) if high else dark
        ink=bg if high else cream
        if not self.isEnabled():tint,ink,high=dark,'#628b70',False
        p.setPen(QColor(tint if high else line));p.setBrush(QColor(tint))
        p.drawPolygon(poly([(0,0),(w-z-1,0),(w-1,z),(w-1,h-1),(0,h-1)]))
        if self.number:
            cursor=max(12,h//3)
            drawicon(p,self.iconName,cursor,(h-26)/2,26,bg if high else leaf)
            p.setFont(font(11,True));p.setPen(QColor(bg if high else mint))
            p.drawText(0,0,w-48,h,Qt.AlignmentFlag.AlignRight|Qt.AlignmentFlag.AlignVCenter,self.number)
            p.setPen(QPen(QColor(bg if high else leaf),2));p.drawPolyline(poly([(w-32,h/2-5),(w-27,h/2),(w-32,h/2+5)]))
            p.setPen(QColor(ink));p.setFont(font(max(14,min(20,int(h*.34),w//22)),True))
            p.drawText(cursor+47,0,w-100,h,Qt.AlignmentFlag.AlignVCenter,self.text())
            if high:p.drawPixmap(w-27,0,27,h,self.hatch)
        else:
            p.setFont(font(12 if self.mini else min(15,max(11,int((w-32)/max(len(self.text()),1)*1.5))),True))
            p.setPen(QColor(ink)); a=14 if self.iconName else 0
            if a: drawicon(p,self.iconName,12,(h-17)/2,17,ink)
            p.drawText(a,0,w-a,h,Qt.AlignmentFlag.AlignCenter,self.text())
        p.end()

class Meter(QWidget):
    def __init__(self):
        super().__init__();self.setFixedHeight(12); self.val=0;self.tick=QElapsedTimer();self.tick.start()
        self.timer=QTimer(self);self.timer.timeout.connect(self.update)
    def set(self,value):
        self.val=value
        if value<0:self.timer.start(50)
        else:self.timer.stop()
        self.update()
    def paintEvent(self,e):
        p=QPainter(self);w=self.width();h=self.height()
        pos=int((w+80)*(self.tick.elapsed()%1600)/1600)-80
        p.fillRect(0,0,w,h,QColor(dark))
        for x in range(0,w,3):
            for y in range((x//3%2)*2,h,4):
                solid=pos<x<pos+80 if self.val<0 else x<self.val*w
                p.fillRect(x,y,2,2,QColor(leaf if solid else line))
        p.end()

class Frame(QWidget):
    def __init__(self):
        super().__init__()
        self.stamp=QPixmap(str(art/'press_rule.png'))
        self.track=QPixmap(str(art/'press_track.png'))
    def paintEvent(self,e):
        p=QPainter(self);w,h=self.width(),self.height()
        p.fillRect(self.rect(),QColor(bg))
        p.setOpacity(.34)
        for x in [0,w-12]: p.drawTiledPixmap(x,0,12,h,self.track)
        p.setOpacity(1)
        p.setPen(QPen(QColor(line),1))
        p.drawPolyline(poly([(26,72),(w*.26,72),(w*.26+15,57),(w-240,57)]))
        p.drawLine(26,h-64,w-26,h-64)
        p.drawTiledPixmap(w-181,h-68,155,8,self.stamp)
        p.setBrush(QColor(leaf));p.setPen(Qt.PenStyle.NoPen)
        for x in (0,10,20):
            p.drawPolygon(poly([(33+x,47),(43+x,23),(50+x,23),(40+x,47)]))
        p.end()
