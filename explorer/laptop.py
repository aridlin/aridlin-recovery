"""Compact controls for the Files workspace."""
from PyQt6.QtCore import Qt
from PyQt6.QtGui import QPainter, QColor
from PyQt6.QtWidgets import QSizePolicy
from dumbass import tile, RISING
from folderart import platter
from instruments import Key, font, drawicon, poly, bg, dark, line, mint, cream, leaf
from navigation import symbol


class DockKey(Key):
    docked = False

    def dock(self, enabled, width):
        self.docked = enabled
        if enabled:
            self.setSizePolicy(QSizePolicy.Policy.Fixed,QSizePolicy.Policy.Ignored)
            self.setFixedWidth(width)
            self.setMinimumHeight(24)
        else:
            self.setSizePolicy(QSizePolicy.Policy.Ignored,QSizePolicy.Policy.Fixed)
            self.setMinimumWidth(36)
            self.setMaximumWidth(16777215)
            self.setMinimumHeight(36)
        self.update()

    def paintEvent(self,event):
        if not self.docked:
            return super().paintEvent(event)
        p=QPainter(self)
        w,h=self.width(),self.height()
        high=self.hasFocus() or self.isDown()
        paper=leaf if high else '#155835' if self.underMouse() else dark
        ink=bg if high else cream if self.isEnabled() else mint
        accent=bg if high else leaf if self.isEnabled() else mint
        p.setBrush(QColor(paper))
        p.setPen(QColor(leaf if high or self.underMouse() else line))
        p.drawPolygon(poly([(0,0),(w-8,0),(w-1,7),(w-1,h-1),(0,h-1)]))
        p.drawTiledPixmap(w-8,8,7,h-9,tile(RISING,4 if high else 2,accent))
        caption=h>=42 and w>=60
        size=min(23,h-20 if caption else h-5)
        drawicon(p,self.iconName,(w-size-3)/2,(h-size-(14 if caption else 0))/2,size,accent)
        if caption:
            p.setFont(font(11,True))
            p.setPen(QColor(ink))
            p.drawText(0,(h+size-12)//2,w-3,16,Qt.AlignmentFlag.AlignCenter,self.text())
        p.end()


def compact_strip(pane):
    strip=pane.strip
    w,h=strip.width(),strip.height()
    active=pane is pane.owner.active
    p=QPainter(strip)
    p.setRenderHint(QPainter.RenderHint.Antialiasing)
    p.fillRect(strip.rect(),QColor(bg))
    p.drawTiledPixmap(0,0,w,h,tile(RISING,2,line))
    p.setPen(Qt.PenStyle.NoPen)
    p.setBrush(QColor(leaf if active else line))
    p.drawPolygon(poly([(0,0),(44,0),(32,h),(0,h)]))
    p.setPen(QColor(bg if active else cream))
    p.setFont(font(16,True,True))
    p.drawText(0,0,36,h,Qt.AlignmentFlag.AlignCenter,strip.number)
    p.translate(69,h/2)
    p.scale(.53,.53)
    mark=symbol(pane.cwd,pane.repo==pane.cwd)
    if mark!='folder':
        platter(p,active,strip.angle,mark)
    elif strip.kind in ('usb','winusb'):
        strip.flash(p,active)
    elif strip.kind=='win':
        strip.windows(p,active)
    elif strip.kind=='sd':
        strip.card(p,active)
    else:
        strip.disks(p,active)
    p.end()
