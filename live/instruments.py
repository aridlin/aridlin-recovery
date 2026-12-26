"""Small native Qt controls. All decoration is local vector geometry or Aridlin art."""
from dumbass import gradient as screenprint, tile, RISING, DOTS, VERTICAL
from PyQt6.QtCore import Qt, QRect, QPoint, QRectF, QPointF, QTimer, QSize, QElapsedTimer
from PyQt6.QtGui import QPainter,QPainterPath,QColor,QPolygonF,QPen,QFont,QPixmap,QRegion
from PyQt6.QtWidgets import QPushButton,QWidget,QSizePolicy
from pathlib import Path
import os


def reduced_motion():
    return os.environ.get('ARID_REDUCED_MOTION')=='1'


def set_reduced_motion(enabled):
    os.environ['ARID_REDUCED_MOTION']='1' if enabled else '0'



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
    shapes = {
        'pin':[(7,3,17,3,16,11,20,15,4,15,8,11,7,3),(12,15,12,22)],
        'focus':[(2,9,2,3,9,3),(15,3,22,3,22,9),(22,15,22,21,15,21),(9,21,2,21,2,15),(8,9,16,9,16,15,8,15,8,9)],
        'both':[(2,4,22,4,22,20,2,20,2,4),(12,4,12,20)],
        'keys':[(1,5,23,5,23,19,1,19,1,5),(7,16,17,16)]+[(x,y,x+.45,y) for y in (9,12.5) for x in (5,9.5,14,18.5)],
        'terminal':[(2,4,22,4,22,20,2,20,2,4),(6,9,9,12,6,15),(12,15,17,15)],
        'usb':[(7,8,7,22,17,22,17,8,7,8),(9,8,9,2,15,2,15,8),(10,18,14,18)],
        'sd':[(5,2,16,2,20,7,20,22,5,22,5,2),(8,5,8,10),(11,5,11,10),(14,5,14,10)],
        'copy':[(9,8,21,8,21,22,9,22,9,8),(5,16,3,16,3,2,15,2,15,5)],
        'paste':[(7,5,3,5,3,22,21,22,21,5,17,5),(8,2,16,2,16,7,8,7,8,2),(8,12,16,12),(8,16,14,16)],
        'cut':[(4,2,17,16),(20,2,7,16),(3,16,7,16,7,21,3,21,3,16),(17,16,21,16,21,21,17,21,17,16)],
        'edit':[(3,21,4,16,17,3,21,7,8,20,3,21),(14,6,18,10)],
        'rename':[(4,6,4,3,20,3,20,6),(12,4,12,20),(8,21,16,21)],
        'delete':[(2,6,22,6),(5,7,6,22,18,22,19,7),(9,5,9,2,15,2,15,5),(10,10,10,18),(14,10,14,18)],
        'plus':[(3,12,21,12),(12,3,12,21)],
        'minus':[(3,12,21,12)],
        'up':[(3,12,12,3,21,12),(12,4,12,22)],
        'file':[(5,2,14,2,20,8,20,22,5,22,5,2),(14,2,14,8,20,8),(9,13,16,13),(9,17,14,17)],
        'close':[(4,4,20,20),(4,20,20,4)],
        'history':[(3,4,3,10,9,10),(12,6,12,13,16,15)],
        'user':[(3,22,3,18,8,14,16,14,21,18,21,22)],
        'open':[(4,9,4,21,17,21,17,16),(11,3,21,3,21,13),(21,3,10,14)],
        'settings':[(2,7,7,7),(13,7,22,7),(2,17,12,17),(18,17,22,17)],
    }
    for points in shapes.get(kind,()):path(*points)
    if kind=='user':ring(12,7,4)
    if kind=='settings':ring(10,7,3);ring(15,17,3)
    if kind=='history':p.drawArc(QRectF(3,3,18,18),180*16, -309*16)
    if kind=='disk':
        path(2,15,5,4,19,4,22,15,22,20,2,20,2,15,22,15);path(6,18,8,18);path(15,9,16,10,19,7)
    if kind=='search':
        ring(10,10,7);path(15,15,22,22)
    if kind=='folder':
        p.setBrush(Qt.BrushStyle.NoBrush)
        p.drawPolygon(poly([(2,20),(2,4),(10,4),(13,7),(20,7),(20,10),(22.5,10),(19.5,20)]))
        path(2,20,5,10,20,10)
    if kind=='git':
        p.setBrush(Qt.BrushStyle.NoBrush)
        branch=QPainterPath(QPointF(18,8.5))
        branch.cubicTo(18,15,6,11,6,17)
        p.drawPath(branch)
        path(6,7,6,17)
        for cx,cy in ((6,4.5),(18,6),(6,19.5)):ring(cx,cy,2.5)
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

class PrintedPanel(QWidget):
    """Patterned corner stock for status and output panels."""
    def __init__(self,parent=None):
        super().__init__(parent)
        self.dots=screenprint(272,160,leaf,RISING)

    def paintEvent(self,event):
        p=QPainter(self)
        w,h=self.width(),self.height()
        p.fillRect(self.rect(),QColor(dark))
        p.setOpacity(.16)
        p.drawPixmap(w-272,h-160,self.dots)
        p.end()


class Key(QPushButton):
    def __init__(self,title,act,icon='',number='',primary=False,mini=False):
        super().__init__(title)
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        self.iconName=icon;self.number=number;self.primary=primary;self.mini=mini
        self.setSizePolicy(QSizePolicy.Policy.Expanding,QSizePolicy.Policy.Expanding if number else QSizePolicy.Policy.Fixed)
        self.setMinimumHeight(36 if mini else 44)
        if number:self.setMaximumHeight(84)
        self.clicked.connect(lambda:act())
        self.dots=screenprint(104,88,leaf,RISING)
        self.reverse=screenprint(104,88,bg)
    def sizeHint(self):
        return QSize(94 if self.mini else 160,38 if self.mini else (64 if self.number else 49))
    def keyPressEvent(self,event):
        if event.key() in (Qt.Key.Key_Return,Qt.Key.Key_Enter) and not event.modifiers():
            if not event.isAutoRepeat():self.click()
            return
        super().keyPressEvent(event)
    def highlighted(self):
        return self.underMouse() or self.hasFocus()
    def enterEvent(self,e):
        super().enterEvent(e)
        if reduced_motion():return
        if not hasattr(self,'roll'):
            self.roll = QElapsedTimer()
            self.pulse = QTimer(self)
            self.pulse.timeout.connect(self.update)
        self.roll.start()
        self.pulse.start(16)
        self.update()
    def leaveEvent(self,e):super().leaveEvent(e);self.update()
    def paintEvent(self,e):
        p=QPainter(self)
        w,h=self.width(),self.height()
        z=min(18,h//4)
        # A parked pointer and a primary action must leave the Enter target clear.
        high=self.isEnabled() and (self.hasFocus() or self.isDown())
        if not self.isEnabled():
            tint,ink,edge=dark,'#628b70',line
        elif high:
            tint=cream if self.isDown() else leaf
            ink,edge=bg,tint
        elif self.highlighted():
            tint,ink,edge='#155835',cream,leaf
        else:
            tint,ink,edge=dark,leaf if self.primary else cream,line
        p.setPen(QColor(edge));p.setBrush(QColor(tint))
        p.drawPolygon(poly([(0,0),(w-z-1,0),(w-1,z),(w-1,h-1),(0,h-1)]))
        if self.isEnabled() and w>=82:
            band=min(102 if self.number else 66,w//4)
            p.save()
            p.setClipRegion(QRegion(poly([(w-band,1),(w-z-1,1),(w-2,z),(w-2,h-2),(w-band-h*.25,h-2)]).toPolygon()))
            p.setOpacity(.23 if high else .36)
            p.drawPixmap(w-band,0,self.reverse if high else self.dots,0,0,band,h)
            p.setOpacity(.58 if high else .50)
            p.drawTiledPixmap(w-12,0,12,h,tile(VERTICAL,4,bg if high else leaf))
            p.restore()
        if hasattr(self,'pulse') and self.pulse.isActive():
            phase = self.roll.elapsed()/235
            if phase >= 1 or not self.underMouse():
                self.pulse.stop()
            else:
                # A narrow band of offset halftone dots rolls under the type.
                x = int((w+42)*phase*(2-phase))-42
                for y in range(3,h-2,4):
                    for j in range(10):
                        dx = x+j*4+(y//4)%2*2
                        if dx < w-3-max(0,z-y):
                            size = min(j+1,10-j,3)
                            p.fillRect(dx,y,size,size,QColor(255,255,225,140))
        if self.number:
            cursor=max(12,h//3)
            drawicon(p,self.iconName,cursor,(h-26)/2,26,bg if high else leaf)
            p.setFont(font(11,True));p.setPen(QColor(bg if high else mint))
            if w>=320:p.drawText(0,0,w-48,h,Qt.AlignmentFlag.AlignRight|Qt.AlignmentFlag.AlignVCenter,self.number)
            p.setPen(QPen(QColor(bg if high else leaf),2));p.drawPolyline(poly([(w-32,h/2-5),(w-27,h/2),(w-32,h/2+5)]))
            p.setPen(QColor(ink));p.setFont(font(max(12,min(20,int(h*.34),w//22,int((w-cursor-104)/(.61*max(1,len(self.text())))))),True))
            p.drawText(cursor+47,0,w-100,h,Qt.AlignmentFlag.AlignVCenter,self.text())

        else:
            p.setFont(font(12 if self.mini else min(15,max(11,int((w-32)/max(len(self.text()),1)*1.5))),True))
            p.setPen(QColor(ink)); a=14 if self.iconName else 0
            if a: drawicon(p,self.iconName,12 if self.text() else (w-17)/2,(h-17)/2,17,ink)
            p.drawText(a,0,w-a,h,Qt.AlignmentFlag.AlignCenter,self.text())
        p.end()

class MenuKey(Key):
    """Numbered rows share one highlight, including under a parked pointer."""
    def __init__(self,title,act,icon,number,group):
        super().__init__(title,act,icon,number)
        self.group=group
        group.append(self)
        self.setMouseTracking(True)

    def highlighted(self):
        focus=self.window().focusWidget()
        return self.hasFocus() if focus in self.group else self.underMouse()

    def mouseMoveEvent(self,event):
        if self.window().focusWidget() in self.group and not self.hasFocus():
            self.setFocus(Qt.FocusReason.MouseFocusReason)
        super().mouseMoveEvent(event)

    def focusInEvent(self,event):
        super().focusInEvent(event)
        for key in self.group:key.update()

    def keyPressEvent(self,event):
        k=event.key()
        rows=[key for key in self.group if key.isVisible() and key.isEnabled()]
        if not event.modifiers() and self in rows:
            i=rows.index(self)
            targets={Qt.Key.Key_Up:i-1,Qt.Key.Key_Down:i+1,Qt.Key.Key_Home:0,Qt.Key.Key_End:-1}
            if k in targets:
                rows[targets[k]%len(rows)].setFocus(Qt.FocusReason.TabFocusReason)
                return
        super().keyPressEvent(event)

class Meter(QWidget):
    def __init__(self):
        super().__init__();self.setFixedHeight(12); self.val=0;self.tick=QElapsedTimer();self.tick.start()
        self.timer=QTimer(self);self.timer.timeout.connect(self.update)
    def set(self,value):
        self.val=value
        if value<0 and not reduced_motion():self.timer.start(50)
        else:self.timer.stop()
        self.update()
    def paintEvent(self,e):
        p=QPainter(self);w=self.width();h=self.height()
        pos=int((w+80)*(self.tick.elapsed()%1600)/1600)-80
        p.fillRect(0,0,w,h,QColor(dark))
        p.drawTiledPixmap(0,0,w,h,tile(DOTS,2,line))
        if self.val<0:
            p.drawTiledPixmap(0 if reduced_motion() else pos,0,w if reduced_motion() else 80,h,tile(RISING,5,leaf))
        else:
            p.drawTiledPixmap(0,0,int(w*self.val),h,tile(DOTS,5,leaf))
        p.end()

class Frame(QWidget):
    compactFrame=False
    def __init__(self):
        super().__init__()
        self.stamp=QPixmap(str(art/'press_rule.png'))
        self.dots=screenprint(392,100,leaf)
        self.fold=QPixmap(str(art/'press_fold.png'))
        self.track=QPixmap(str(art/'press_track.png'))
    def paintEvent(self,e):
        p=QPainter(self);w,h=self.width(),self.height()
        p.fillRect(self.rect(),QColor(bg))
        p.setOpacity(.23)
        p.drawPixmap(w-392,0,self.dots)
        p.save()
        p.translate(0,h)
        p.rotate(180)
        p.drawPixmap(-392,0,self.dots)
        p.restore()
        p.save()
        if self.compactFrame:p.translate(0,-20)
        p.setOpacity(.24)
        p.setClipRegion(QRegion(poly([(12,73),(191,73),(12,184)]).toPolygon()))
        p.drawPixmap(0,73,203,119,self.fold)
        p.restore()
        p.setOpacity(.58)
        for x in [0,w-12]: p.drawTiledPixmap(x,0,12,h,self.track)
        p.setOpacity(1)
        p.setPen(QPen(QColor(line),1))
        top,step,bottom=(52,6,h-38) if self.compactFrame else (72,15,h-64)
        p.drawPolyline(poly([(26,top),(w*.26,top),(w*.26+step,top-step),(w-240,top-step)]))
        p.drawLine(26,bottom,w-26,bottom)
        p.drawTiledPixmap(w-181,bottom-4,155,8,self.stamp)
        if self.compactFrame:p.translate(0,-8)
        p.setBrush(QColor(leaf));p.setPen(Qt.PenStyle.NoPen)
        for x in (0,10,20):
            p.drawPolygon(poly([(33+x,47),(43+x,23),(50+x,23),(40+x,47)]))
        p.end()


class PressReveal(QWidget):
    """Sweep the previous page off the paper in staggered strips."""
    def __init__(self, target):
        if reduced_motion():
            super().__init__(target)
            self.hide()
            self.deleteLater()
            return
        # A transparent page grabbed by itself gets the platform's window
        # color. Capture its composed backdrop before changing the stack.
        window = target.window()
        old = window.grab(QRect(target.mapTo(window,QPoint()),target.size()))
        super().__init__(target)
        self.old = old
        self.setGeometry(target.rect())
        self.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents)
        self.elapsed = QElapsedTimer()
        self.elapsed.start()
        self.timer = QTimer(self)
        self.timer.timeout.connect(self.update)
        self.timer.start(16)
        self.show()
        self.raise_()
        QTimer.singleShot(0,self.raise_)

    def paintEvent(self, event):
        t = min(1, self.elapsed.elapsed()/380)
        if t >= 1:
            self.hide()
            self.deleteLater()
            return
        painter = QPainter(self)
        for i,y in enumerate(range(0,self.height(),24)):
            phase = max(0,min(1,(t-.12*y/self.height()-.045*(i%3))/.79))
            x = int((self.width()+90)*phase*(2-phase))-85
            painter.drawPixmap(x+64,y,self.old,x+64,y,self.width(),24)
            painter.fillRect(x+48,y,16,24,QColor(bg))
            for j in range(12):
                size = 1+j//4
                for k in range(6):
                    painter.fillRect(x+j*4+2*(k%2),y+k*4,size,size,QColor(leaf))
        painter.end()
