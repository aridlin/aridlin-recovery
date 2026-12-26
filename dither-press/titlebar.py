"""Use the press masthead as native move and resize handles."""
from PyQt6.QtCore import QEvent, Qt
from PyQt6.QtGui import QPainter, QPen, QColor
from PyQt6.QtWidgets import QHBoxLayout, QWidget
from instruments import Key, poly, dark, line, leaf, cream, bg
from dumbass import tile, RISING


class WindowButton(Key):
    def __init__(self,name,action):
        super().__init__('',action,mini=True)
        self.setFixedSize(44,36)
        self.rename(name)

    def rename(self,name):
        self.setAccessibleName(name)
        self.setToolTip(name)
        self.update()

    def paintEvent(self,event):
        name=self.accessibleName()
        active=self.highlighted() or self.isDown()
        tint='#ff9281' if name=='Close' else leaf
        p=QPainter(self)
        w,h=self.width()-1,self.height()-1
        p.setPen(QColor(tint if active else line))
        p.setBrush(QColor((cream if self.isDown() else tint) if active else dark))
        p.drawPolygon(poly([(0,0),(w-8,0),(w,8),(w,h),(0,h)]))
        p.drawTiledPixmap(w-6,9,6,h-9,tile(RISING,3,bg if active else line))
        p.setPen(QPen(QColor(bg if active else cream),2))
        if name=='Minimize':
            p.drawLine(13,23,25,23)
        elif name=='Maximize':
            p.drawRect(13,12,12,11)
        elif name=='Restore':
            p.drawRect(15,10,11,10)
            p.drawRect(12,13,11,10)
        else:
            p.setRenderHint(QPainter.RenderHint.Antialiasing)
            p.drawLine(14,12,25,23)
            p.drawLine(14,23,25,12)


class Grip(QWidget):
    def __init__(self,window,edges,cursor):
        super().__init__(window)
        self.edges=edges
        self.setCursor(cursor)

    def mousePressEvent(self,event):
        if event.button()==Qt.MouseButton.LeftButton:
            self.window().windowHandle().startSystemResize(self.edges)


class TitleBar(QWidget):
    def __init__(self,w):
        super().__init__(w)
        w.setWindowFlag(Qt.WindowType.FramelessWindowHint)
        buttons=QHBoxLayout()
        buttons.setSpacing(4)
        self.maximize=WindowButton('Maximize',self.toggle)
        for button in (WindowButton('Minimize',w.showMinimized),self.maximize,WindowButton('Close',w.close)):
            buttons.addWidget(button)
        w.head.addLayout(buttons)
        # This transparent surface covers the title and empty space only.
        for label in (w.brandName,w.hud,w.clock):
            label.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents)
        E,C=Qt.Edge,Qt.CursorShape
        self.grips=[Grip(w,e,c) for e,c in (
            (E.LeftEdge,C.SizeHorCursor),(E.RightEdge,C.SizeHorCursor),
            (E.TopEdge,C.SizeVerCursor),(E.BottomEdge,C.SizeVerCursor),
            (E.LeftEdge|E.TopEdge,C.SizeFDiagCursor),(E.RightEdge|E.BottomEdge,C.SizeFDiagCursor),
            (E.RightEdge|E.TopEdge,C.SizeBDiagCursor),(E.LeftEdge|E.BottomEdge,C.SizeBDiagCursor))]
        w.installEventFilter(self)

    def eventFilter(self,w,event):
        if event.type() in (QEvent.Type.Resize,QEvent.Type.Show,QEvent.Type.WindowStateChange):
            self.maximize.rename('Restore' if w.isMaximized() else 'Maximize')
            width,height=w.width(),w.height()
            self.setGeometry(0,0,max(1,width-max(22,min(110,width//18))-152),56)
            for grip,rect in zip(self.grips,(
                (0,0,7,height),(width-7,0,7,height),(0,0,width,7),(0,height-7,width,7),
                (0,0,12,12),(width-12,height-12,12,12),(width-12,0,12,12),(0,height-12,12,12))):
                grip.setGeometry(*rect)
                grip.setVisible(not w.isMaximized())
                grip.raise_()
        return False

    def toggle(self):
        w=self.window()
        if w.isMaximized():w.showNormal()
        else:w.showMaximized()

    def mouseDoubleClickEvent(self,event):
        if event.button()==Qt.MouseButton.LeftButton:self.toggle()

    def mousePressEvent(self,event):
        if event.button()==Qt.MouseButton.LeftButton:
            self.window().windowHandle().startSystemMove()
        elif event.button()==Qt.MouseButton.RightButton:
            handle=self.window().windowHandle()
            if hasattr(handle,"showSystemMenu"):handle.showSystemMenu()
