"""Dither Press volume strip and disk activity indicator."""
from PyQt6.QtCore import Qt, QTimer, QRectF, QStorageInfo
from PyQt6.QtGui import QColor, QPainter, QPen, QPixmap
from PyQt6.QtWidgets import QWidget
from volumes import classify
from instruments import reduced_motion, art, bg, cream, dark, font, leaf, line, mint, poly


def volume_kind(path, vol=None):
    if vol is None:
        vol = QStorageInfo(str(path))
    return classify(vol.rootPath(), bytes(vol.device()))


def panes(p, size, phase, active):
    """Four glass plates, lit one diagonal at a time."""
    p.setPen(Qt.PenStyle.NoPen)
    for i in range(4):
        x, y = i % 2, i // 2
        lit = active and int(phase * 5) == x + y
        p.setBrush(QColor(cream if lit else leaf if active else mint))
        p.drawRect(QRectF((x-1)*size+1,(y-1)*size+1,size-2,size-2))


class Platter(QWidget):
    def __init__(self, pane, number):
        super().__init__()
        self.pane = pane
        self.number = number
        self.setFixedHeight(68)
        self.mast = QPixmap(str(art/'press_mast.png'))
        self.angle = 0
        self.kind = 'disk'
        self.identity = None
        self.spin = QTimer(self)
        self.spin.timeout.connect(self.rotate)
        if not reduced_motion():self.spin.start(65)

    def setVolume(self, vol):
        # A selection change reuses the mount. Never inspect the filesystem
        # while drawing frames or animating.
        key = (self.pane.cwd, vol.rootPath(), bytes(vol.device()))
        if key != self.identity:
            self.identity = key
            self.kind = volume_kind(self.pane.cwd, vol)
        self.update()

    def rotate(self):
        if getattr(self.pane.owner,'active',None) is self.pane and self.isVisible():
            self.angle = (self.angle + (18 if self.pane.owner.job else 3)) % 360
            self.update(self.width()-130,0,130,self.height())

    def mousePressEvent(self, event):
        self.pane.tree.setFocus()

    def paintEvent(self, event):
        p = QPainter(self)
        w,h = self.width(),self.height()
        active = getattr(self.pane.owner,'active',None) is self.pane
        paper = leaf if active else dark
        ink = bg if active else cream
        # On a narrow split, reserve the available space for actual paths.
        reserve = 202 if w >= 420 else 140 if w >= 315 else 0
        text_width = max(0, w-reserve-88)
        p.fillRect(self.rect(),QColor(paper))
        p.setPen(Qt.PenStyle.NoPen)
        if reserve:
            p.fillRect(w-reserve,0,reserve,h,QColor(dark))
            p.setOpacity(1 if active else .34)
            p.drawPixmap(w-reserve,0,reserve,h,self.mast)
            p.setOpacity(1)
            p.setBrush(QColor(paper))
            p.drawPolygon(poly([(w-reserve,0),(w-reserve*0.63,0),(w-reserve,h)]))
        p.setBrush(QColor(bg if active else line))
        p.drawPolygon(poly([(0,0),(80,0),(55,h),(0,h)]))
        p.setPen(QColor(leaf if active else mint))
        p.setFont(font(29,True,True))
        p.drawText(12,44,self.number)
        name = self.pane.cwd.name or '/'
        p.setPen(QColor(ink))
        p.setFont(font(25 if w>490 else 18,True,True))
        p.drawText(85,33,p.fontMetrics().elidedText(name,Qt.TextElideMode.ElideMiddle,text_width))
        p.setFont(font(11,True))
        p.drawText(86,53,p.fontMetrics().elidedText(self.pane.volume,Qt.TextElideMode.ElideRight,text_width))
        if reserve:
            p.translate(w-58,34)
            p.setRenderHint(QPainter.RenderHint.Antialiasing)
            if getattr(self.pane,'draw_folder',None) and self.pane.draw_folder(p,active,self.angle):
                pass
            elif self.kind in ('usb', 'winusb'):
                self.flash(p, active)
            elif self.kind == 'win':
                self.windows(p, active)
            elif self.kind == 'sd':
                self.card(p, active)
            else:
                self.disks(p, active)
        p.end()

    def disks(self, p, active):
        p.setBrush(QColor(bg))
        for y in (16,8,0,-8):
            p.setPen(QPen(QColor(leaf if active else mint),1.2))
            p.drawEllipse(QRectF(-42,y-16,84,32))
        p.setBrush(Qt.BrushStyle.NoBrush)
        for r in range(10,41,4):
            oval = QRectF(-r,-8-r*.38,2*r,r*.76)
            p.setPen(QPen(QColor(line),1))
            p.drawEllipse(oval)
            p.setPen(QPen(QColor(cream if active else mint),1))
            p.drawArc(oval,16*(self.angle+r),16*55)
            p.drawArc(oval,16*(self.angle+172+r),16*74)
        p.setBrush(QColor(cream))
        p.drawEllipse(QRectF(-6,-11,12,6))

    def windows(self, p, active):
        # Float a perspective window above a low-profile turntable.
        p.setBrush(QColor(bg))
        p.setPen(QPen(QColor(leaf if active else mint), 1.2))
        for y in (22, 18, 14):
            p.drawEllipse(QRectF(-41,y-8,82,16))
        p.setPen(QPen(QColor(cream if active else mint), 2))
        p.drawArc(QRectF(-35,8,70,12),self.angle*16,90*16)
        p.translate(0,-4)
        p.shear(0,-.12)
        p.scale(1.25,1)
        p.setPen(QPen(QColor(bg), 2))
        p.setBrush(QColor(line))
        p.drawRect(QRectF(-17,-17,37,37))
        p.fillRect(QRectF(-18,-18,36,36),QColor(bg))
        panes(p,17,self.angle/360,active)

    def flash(self, p, active):
        accent = QColor(leaf if active else mint)
        p.rotate(-21)
        p.setBrush(QColor(line))
        p.setPen(QPen(QColor(bg), 1.5))
        p.drawPolygon(poly([(13,-12),(42,-12),(45,-8),(45,12),(13,12)]))
        p.setBrush(QColor(cream if active else mint))
        p.drawRect(13,-12,29,20)
        p.fillRect(14,3,27,4,accent)
        for y in (-8,0):
            p.fillRect(30,y,6,4,QColor(bg))
        p.setBrush(QColor(line))
        p.drawPolygon(poly([(-43,6),(15,5),(18,12),(18,18),(-33,18),(-43,10)]))
        p.setPen(QPen(accent,1.3))
        p.setBrush(QColor(bg))
        p.drawPolygon(poly([(-43,-9),(-36,-16),(15,-16),(15,13),(-36,13),(-43,6)]))
        p.setPen(QPen(QColor(line),2))
        p.drawLine(-35,-12,10,-12)
        p.drawLine(-35,9,10,9)
        p.fillRect(-38,-5,4,7,accent)
        phase = self.angle/360
        if self.kind == 'winusb':
            p.translate(-9,-1)
            panes(p,10,phase,active)
        else:
            p.setPen(QPen(accent,1.6))
            p.drawLine(-26,-1,4,-1)
            p.drawPolyline(poly([(-20,-1),(-14,-7),(-8,-7)]))
            p.drawPolyline(poly([(-12,-1),(-6,5),(0,5)]))
            p.setBrush(accent)
            p.drawEllipse(-29,-3,4,4)
            p.drawEllipse(-10,-9,3,3)
            p.drawRect(-2,4,3,3)
            p.drawPolygon(poly([(3,-4),(8,-1),(3,2)]))
            if active:
                p.fillRect(-28+int(phase*34),-3,4,4,QColor(cream))

    def card(self, p, active):
        accent = QColor(leaf if active else mint)
        p.scale(.9,.9)
        p.rotate(16)
        p.setPen(QPen(QColor(bg),1.5))
        outline = poly([(-20,-26),(9,-26),(20,-15),(20,26),(-20,26)])
        p.setBrush(QColor(line))
        p.translate(3,2)
        p.drawPolygon(outline)
        p.translate(-3,-2)
        p.setPen(QPen(accent,1.2))
        p.setBrush(QColor(bg))
        p.drawPolygon(outline)
        for i in range(7):
            lit = active and int(self.angle*7/360)==i
            p.fillRect(-17+i*4,-23,3,14 if i%3 else 11,QColor(cream) if lit else accent)
        p.setPen(accent)
        p.setFont(font(16,True,True))
        p.drawText(-13,10,'SD')
        for x in range(-16,17,4):
            p.drawLine(x,21,x+2,15)
