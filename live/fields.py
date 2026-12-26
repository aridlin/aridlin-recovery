"""Clipped text controls. Native input, selection, scrolling and IME stay intact."""
from PyQt6.QtCore import Qt, QEvent, QTimer, QObject
from PyQt6.QtGui import QColor, QPainter, QRegion
from PyQt6.QtWidgets import QComboBox, QLineEdit, QPlainTextEdit, QWidget
from dumbass import tile, RISING, DOTS
from instruments import reduced_motion, leaf, line, mint, poly


class Edges(QWidget):
    def __init__(self,field):
        super().__init__(field)
        self.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents)
        self.setAttribute(Qt.WidgetAttribute.WA_NoSystemBackground)
        self.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        self.field=field
        self.phase=0
        self.timer=QTimer(self)
        self.timer.timeout.connect(self.step)
        field.installEventFilter(self)
        self.fit()
        self.show()

    def fit(self):
        w,h=self.field.width(),self.field.height()
        z=min(10,h//4)
        self.outline=poly([(0,0),(w-z-1,0),(w-1,z),(w-1,h-1),(z,h-1),(0,h-z-1),(0,0)])
        self.field.setMask(QRegion(self.outline.toPolygon()))
        self.setGeometry(self.field.rect())
        self.raise_()

    def step(self):
        self.phase+=1
        self.update()
        if self.phase>=10:self.timer.stop()

    def eventFilter(self,obj,event):
        kind=event.type()
        if kind in (QEvent.Type.Resize,QEvent.Type.Show):
            self.fit()
        if kind in (QEvent.Type.FocusIn,QEvent.Type.Enter):
            self.phase=0
            if not reduced_motion():self.timer.start(24)
        if kind in (QEvent.Type.FocusOut,QEvent.Type.Leave):
            self.update()
        return False

    def paintEvent(self,event):
        p=QPainter(self)
        w,h=self.width(),self.height()
        active=self.field.hasFocus()
        ink='#ff9281' if self.field.property('warning') else leaf
        p.setPen(QColor(ink if active else mint if self.field.underMouse() else line))
        p.drawPolyline(self.outline)
        p.setOpacity(1 if active else .72)
        p.fillRect(1,1,3,min(18,h//2),QColor(ink))
        p.fillRect(w-27,h-3,24,2,QColor(ink))
        for i in range(min(16,w//12)):
            density=max(1,6-i//2)
            if self.timer.isActive() and abs(i-self.phase)<2:density=8
            p.drawTiledPixmap(w-12-i*8,1,8,5,tile(RISING,density,ink))
            p.drawTiledPixmap(10+i*8,h-6,8,5,tile(DOTS,density,ink))
        p.end()


def style(field):
    if not hasattr(field,'pressEdges'):
        field.pressEdges=Edges(field)


class PressLine(QLineEdit):
    def __init__(self,*args,**kwargs):
        super().__init__(*args,**kwargs)
        self.setStyleSheet('QLineEdit{padding:9px 13px;border:0;background:#092c1a;color:#f4f1d9;selection-background-color:#216c41}')
        style(self)


class PressCombo(QComboBox):
    def __init__(self,*args,**kwargs):
        super().__init__(*args,**kwargs)
        self.setStyleSheet('QComboBox{padding:9px 32px 9px 13px;background:#092c1a;color:#f4f1d9;border:0}')
        style(self)


class PressOutput(QPlainTextEdit):
    def __init__(self,*args,**kwargs):
        super().__init__(*args,**kwargs)
        self.setStyleSheet('QPlainTextEdit{padding:13px;border:0;background:#062416;color:#f4f1d9}')
        style(self)


class FieldFilter(QObject):
    def eventFilter(self,obj,event):
        if event.type()==QEvent.Type.Polish and isinstance(obj,(QLineEdit,QComboBox,QPlainTextEdit)):
            style(obj)
        return False


def install(app):
    app.pressFieldFilter=FieldFilter(app)
    app.installEventFilter(app.pressFieldFilter)


class PanelEdge(QWidget):
    """Fixed rim for one whole surface, independent of scrolling content."""
    def __init__(self, surface):
        super().__init__(surface)
        self.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents)
        self.setAttribute(Qt.WidgetAttribute.WA_NoSystemBackground)
        self.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        self.surface = surface
        surface.installEventFilter(self)
        self.fit()
        self.show()

    def fit(self):
        w,h = self.surface.width(),self.surface.height()
        z = max(0,min(14,w//12,h//5))
        self.surface.setMask(QRegion(poly([(0,0),(w-z,0),(w,z),(w,h),(z,h),(0,h-z)]).toPolygon()))
        self.setGeometry(self.surface.rect())
        self.raise_()

    def eventFilter(self,obj,event):
        if event.type() in (QEvent.Type.Resize,QEvent.Type.Show):
            self.fit()
        elif event.type() in (QEvent.Type.FocusIn,QEvent.Type.FocusOut,
                               QEvent.Type.DynamicPropertyChange):
            self.update()
        return False

    def paintEvent(self,event):
        w,h = self.width()-1,self.height()-1
        z = min(14,(w+1)//12,(h+1)//5)
        if z < 2:
            return
        p = QPainter(self)
        hot = self.surface.property('activePane') or self.surface.hasFocus()
        ink = QColor(leaf if hot else '#328657')
        p.setPen(ink)
        p.drawPolyline(poly([(0,0),(w-z,0),(w,z),(w,h),(z,h),(0,h-z),(0,0)]))
        p.fillRect(0,0,29,2,ink)
        p.fillRect(0,0,2,12,ink)
        p.fillRect(w-27,h-1,28,2,ink)
        p.fillRect(w-1,h-12,2,12,ink)
        for i in range(min(11,w//22)):
            p.drawTiledPixmap(w-z-7-i*8,1,8,4,tile(RISING,6-i//2,leaf if hot else mint))
        p.end()


def frame(surface):
    if not hasattr(surface,'pressFrame'):
        surface.pressFrame = PanelEdge(surface)
    return surface
