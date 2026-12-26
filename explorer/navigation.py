"""Per-pane navigation, breadcrumbs and internal folder drops."""
from dataclasses import dataclass, field
from functools import lru_cache
from pathlib import Path
from PyQt6.QtCore import QEvent, QMimeData, QRect, QRectF, Qt, QItemSelection, QItemSelectionModel
from PyQt6.QtGui import QColor, QDrag, QIcon, QPainter, QPen, QPixmap
from PyQt6.QtWidgets import (QListWidget,QListWidgetItem,
                             QTabBar,QAbstractButton)
from instruments import bg, dark, leaf, mint, cream, line, font
from fileview import icon

FOLDER_MIME='application/x-aridlin-navigation'
Mouse=Qt.MouseButton
Role=Qt.ItemDataRole.UserRole
SYMBOLS={
    'download':'down','downloads':'down','documents':'doc','pictures':'image','dcim':'image',
    'photos':'image','videos':'movie','movies':'movie','music':'audio','desktop':'screen',
    'src':'code','code':'code','projects':'code','.git':'git','windows':'win','system32':'win',
    'appdata':'settings','.config':'settings','android':'phone','trash':'trash','.trash':'trash',
}


def symbol(path,repo=False):
    if repo:return 'git'
    if path==Path.home():return 'home'
    return SYMBOLS.get(path.name.casefold(),'folder')


def draw_mark(p,mark,color):
    p.save()
    p.setRenderHint(QPainter.RenderHint.Antialiasing)
    p.setPen(QPen(QColor(color),1.85,Qt.PenStyle.SolidLine,Qt.PenCapStyle.RoundCap,Qt.PenJoinStyle.RoundJoin))
    p.setBrush(Qt.BrushStyle.NoBrush)
    def path(*coords):
        for i in range(0,len(coords)-2,2):p.drawLine(*coords[i:i+4])
    if mark=='down':
        path(12,2,12,16);path(5,9,12,16,19,9);path(3,17,3,21,21,21,21,17)
    elif mark=='git':
        path(6,7,6,18);path(18,9,18,11,15,14,9,14,6,17)
        for x,y in [(6,4),(18,6),(6,20)]:p.drawEllipse(QRectF(x-2.5,y-2.5,5,5))
    elif mark=='home':
        path(2,12,12,2,22,12);path(5,10,5,21,10,21,10,15,14,15,14,21,19,21,19,10)
    elif mark=='image':
        p.drawRect(2,4,20,16);path(2,18,9,10,18,20);p.drawEllipse(14,7,4,4)
    elif mark=='movie':
        p.drawRect(2,5,14,14);path(16,11,22,6,22,18,16,14)
    elif mark=='audio':
        path(9,17,9,6,20,3,20,15);p.drawEllipse(3,15,6,5);p.drawEllipse(14,13,6,5)
    elif mark=='doc':
        path(5,2,14,2,19,7,19,22,5,22,5,2);path(14,2,14,7,19,7);path(9,12,15,12);path(9,16,14,16)
    elif mark=='code':
        path(7,6,2,12,7,18);path(17,6,22,12,17,18);path(14,3,10,21)
    elif mark=='phone':
        p.drawRoundedRect(QRectF(6,1,12,22),2,2);path(11,19,13,19)
    elif mark=='screen':
        p.drawRect(2,3,20,14);path(12,17,12,21);path(7,21,17,21)
    else:
        icon(mark).paint(p,0,0,24,24)
    p.restore()


@lru_cache(maxsize=40)
def artwork(mark):
    if mark=='folder':return icon('folder')
    pix=QPixmap(72,72)
    pix.fill(Qt.GlobalColor.transparent)
    p=QPainter(pix);p.scale(3,3)
    draw_mark(p,mark,leaf)
    p.end()
    return QIcon(pix)


def address(pane,obj,event):
    if event.type()==QEvent.Type.Paint and not obj.hasFocus():
        p=QPainter(obj)
        p.fillRect(obj.rect(),QColor(dark))
        p.setFont(font(14,True))
        fm=p.fontMetrics()
        right=obj.width()-15
        pane.crumbs=[]
        for i,path in enumerate((pane.cwd,*pane.cwd.parents)):
            name=path.name or path.drive or ''
            space=right-35
            if space<18:break
            name=fm.elidedText(name,Qt.TextElideMode.ElideMiddle,space)
            x=right-fm.horizontalAdvance(name)
            y=obj.height()//2
            p.setPen(QColor(cream if not i else mint))
            p.drawText(x,y+5,name)
            art=artwork(symbol(path,getattr(pane,'repo',None)==path))
            art.paint(p,x-23,y-9,18,18)
            pane.crumbs.append((QRect(x-26,0,right-x+26,obj.height()),path))
            right=x-40
            if right<8:break
            p.setPen(QColor(leaf))
            p.drawText(right,y+5,'/')
        p.end()
        return True
    if event.type()==QEvent.Type.MouseButtonPress and not obj.hasFocus():
        for rect,path in getattr(pane,'crumbs',[]):
            if rect.contains(event.position().toPoint()):
                if event.button()==Mouse.MiddleButton:
                    pane.tabs.open(path)
                    return True
                if path!=pane.cwd and event.button()==Mouse.LeftButton:
                    pane.go(path)
                    return True
        obj.setFocus()
    return False


def destination(data):
    if data.hasFormat(FOLDER_MIME):
        value=bytes(data.data(FOLDER_MIME)).decode('utf-8','replace')
        if value and Path(value).is_absolute():return Path(value)
    if data.hasUrls() and len(data.urls())==1 and data.urls()[0].isLocalFile():
        path=Path(data.urls()[0].toLocalFile())
        if path.is_dir():return path


class History(QListWidget):
    def __init__(self,pane):
        super().__init__(pane)
        self.pane=pane
        self.setAccessibleName('Folder history')
        self.setStyleSheet('QListWidget{background:#031c10;color:#f4f1d9;border:1px solid #86ee76;}'
                           'QListWidget::item{padding:9px;} QListWidget::item:selected{background:#155835;color:#86ee76;}')
        self.setTextElideMode(Qt.TextElideMode.ElideMiddle)
        self.setDragEnabled(True)
        self.setDragDropMode(self.DragDropMode.DragOnly)
        self.itemClicked.connect(self.visit)
        self.itemActivated.connect(self.visit)
        self.hide()

    def toggle(self):
        if self.isVisible():
            self.hide()
            return
        self.clear()
        for path in self.pane.tabs.live.recent:
            if path==self.pane.cwd:continue
            item=QListWidgetItem(artwork(symbol(path)),str(path),self)
            item.setData(Role,str(path))
            item.setToolTip(str(path))
        if not self.count():
            item=QListWidgetItem('No previous folders',self)
            item.setFlags(Qt.ItemFlag.NoItemFlags)
        y=self.pane.tree.y()
        self.setGeometry(0,y,self.pane.width(),min(self.pane.tree.height(),self.count()*43+10))
        self.show();self.raise_();self.setFocus();self.setCurrentRow(0)

    def visit(self,item):
        if self.isVisible() and item.data(Role):
            self.hide()
            self.pane.go(Path(item.data(Role)))

    def focusOutEvent(self,event):
        super().focusOutEvent(event)
        self.hide()

    def keyPressEvent(self,event):
        if event.key()==Qt.Key.Key_Escape:
            self.hide();self.pane.tree.setFocus()
        else:super().keyPressEvent(event)

    def startDrag(self,actions):
        item=self.currentItem()
        if not item or not item.data(Role):return
        data=QMimeData()
        data.setData(FOLDER_MIME,item.data(Role).encode())
        drag=QDrag(self.pane)
        drag.setMimeData(data);drag.setPixmap(item.icon().pixmap(32,32))
        self.hide()
        drag.exec(Qt.DropAction.CopyAction)


@dataclass(eq=False)
class Tab:
    folder: Path
    recent: list=field(default_factory=list)
    back: list=field(default_factory=list)
    selected: tuple=()
    current: str=''
    query: str=''
    scroll: int=0
    sort: tuple=()
    mixed: bool=False
    media: int=0
    goal: int=18


class CloseTab(QAbstractButton):
    def __init__(self,bar):
        super().__init__(bar)
        self.setFixedSize(23,22)
        self.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        self.clicked.connect(self.close_target)

    def close_target(self):
        bar=self.parentWidget()
        for i in range(bar.count()):
            if bar.tabButton(i,bar.ButtonPosition.RightSide) is self:
                bar.close_tab(i)
                break

    def enterEvent(self,event):
        super().enterEvent(event)
        self.update()

    def leaveEvent(self,event):
        super().leaveEvent(event)
        self.update()

    def paintEvent(self,event):
        p=QPainter(self)
        active=self.underMouse() or self.isDown()
        if active:
            from instruments import poly
            p.setPen(Qt.PenStyle.NoPen)
            p.setBrush(QColor(cream if self.isDown() else leaf))
            p.drawPolygon(poly([(2,2),(16,2),(21,7),(21,20),(6,20),(2,16)]))
        else:
            for y in range(3,19,3):
                p.fillRect(0,y,1,2,QColor(leaf))
                p.fillRect(2,y+1,1,1,QColor(line))
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        p.setPen(QPen(QColor(bg if active else mint),1.6))
        p.drawLine(7,7,15,15)
        p.drawLine(7,15,15,7)


class Tabs(QTabBar):
    def __init__(self,pane):
        super().__init__(pane)
        self.pane=pane
        self.live=None
        self.closed=[]
        self.pending=None
        self.setAccessibleName('Folder tabs')
        self.setExpanding(False)
        self.setDrawBase(False)
        self.setMovable(True)
        self.setElideMode(Qt.TextElideMode.ElideMiddle)
        self.setUsesScrollButtons(True)
        self.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        self.setAcceptDrops(True)
        self.setStyleSheet('QTabBar::tab{background:#092c1a;color:#abcbab;border:1px solid #216c41;'
            'padding:6px 8px;margin-right:4px;min-width:65px;max-width:175px;}'
            'QTabBar::tab:selected{border-top:2px solid #86ee76;background:#155835;color:#f4f1d9;}'
            'QTabBar::tab:hover{color:#86ee76;}')
        self.setFont(font(12,True))
        self.currentChanged.connect(self.change)
        pane.model.updated.connect(self.restore)
        self.insert(Tab(pane.cwd,back=pane.previous),initial=True)

    def insert(self,state,initial=False):
        self.blockSignals(True)
        n=self.addTab(artwork(symbol(state.folder)),state.folder.name or str(state.folder))
        self.setTabData(n,state)
        self.setTabToolTip(n,str(state.folder))
        self.setCurrentIndex(n)
        self.blockSignals(False)
        if initial:self.live=state
        else:self.change(n)
        self.names()

    def open(self,path=None):
        if self.pane.owner.job:return
        if path is not None:
            for i in range(self.count()):
                if self.tabData(i).folder==path:
                    self.setCurrentIndex(i);self.pane.tree.setFocus()
                    return
            if not path.is_dir():
                self.pane.owner.note('Folder unavailable    '+str(path));return
        self.insert(Tab(path or self.pane.cwd))

    def names(self):
        folders=[self.tabData(i).folder for i in range(self.count())]
        for i,path in enumerate(folders):
            name=path.name or str(path)
            if any(other!=path and other.name==path.name for other in folders):
                name=(path.parent.name or str(path.parent))+' / '+name
            self.setTabText(i,name.replace('&','&&'))
            side=self.ButtonPosition.RightSide
            button=self.tabButton(i,side)
            if self.count()>1:
                if not button:
                    button=CloseTab(self)
                    self.setTabButton(i,side,button)
                button.setAccessibleName('Close tab '+name)
                button.setToolTip('Close tab    '+name)
            elif button:
                self.setTabButton(i,side,None)
                button.deleteLater()

    def remember(self):
        p,t=self.pane,self.live
        if self.pending is t:return
        t.selected=tuple(p.model.fileName(i) for i in p.tree.selectionModel().selectedRows())
        t.current=p.model.fileName(p.tree.currentIndex())
        t.query=p.search.text()
        t.scroll=p.tree.verticalScrollBar().value()
        t.sort=p.model.column,p.model.descending
        t.mixed,t.media,t.goal=p.model.mixed,p.model.media,p.model.goal

    def change(self,i):
        if i<0 or not self.tabData(i) or self.tabData(i) is self.live:return
        p=self.pane
        self.remember()
        self.live=self.tabData(i)
        t=self.live
        self.pending=None
        p.history.hide()
        p.owner.activate(p)
        if p.owner.mixed!=t.mixed:p.owner.toggle_mixed()
        p.previous=t.back
        while not t.folder.is_dir() and t.folder!=t.folder.parent:t.folder=t.folder.parent
        if not t.folder.is_dir():t.folder=Path.home()
        p.go(t.folder,False)
        if t.sort:
            col,desc=t.sort
            p.tree.sortByColumn(col,Qt.SortOrder.DescendingOrder if desc else Qt.SortOrder.AscendingOrder)
        p.search.setText(t.query)
        p.search.setVisible(bool(t.query))
        if t.mixed:
            p.model.media=t.media
        self.pending=t
        p.tree.setFocus()

    def restore(self):
        t,p=self.pending,self.pane
        if not t or p.model.token or p.cwd!=t.folder:return
        if p.model.mixed and p.model.has_more and len(p.model.rows)<t.goal:
            p.model.goal=max(p.model.goal,t.goal)
            if not p.model.collect.isActive():p.model.collect.start(1)
            return
        self.pending=None
        flags=QItemSelectionModel.SelectionFlag
        sel=p.tree.selectionModel()
        selected=set(t.selected)
        if selected or t.current:
            ranges=QItemSelection()
            first=None
            for i,r in enumerate(p.model.rows):
                if r.name==t.current:sel.setCurrentIndex(p.model.index(i,0),flags.NoUpdate)
                if r.name in selected:
                    if first is None:first=i
                elif first is not None:
                    ranges.select(p.model.index(first,0),p.model.index(i-1,3))
                    first=None
            if first is not None:ranges.select(p.model.index(first,0),p.model.index(len(p.model.rows)-1,3))
            sel.select(ranges,flags.ClearAndSelect)
        p.tree.verticalScrollBar().setValue(t.scroll)

    def visited(self,old):
        self.pending=None
        t=self.live
        if old!=self.pane.cwd and t.folder!=self.pane.cwd:
            t.recent=([old]+[x for x in t.recent if x!=old])[:50]
        t.folder=self.pane.cwd
        i=self.currentIndex()
        self.names()
        self.setTabToolTip(i,str(t.folder))
        self.setTabIcon(i,artwork(symbol(t.folder)))

    def close_tab(self,i):
        if self.pane.owner.job or self.count()<=1:return
        state=self.tabData(i)
        self.closed=([state]+self.closed)[:12]
        self.removeTab(i)
        self.names()

    def reopen(self):
        if self.closed:self.insert(self.closed.pop(0))

    def step(self,delta):
        self.setCurrentIndex((self.currentIndex()+delta)%self.count())

    def mousePressEvent(self,event):
        if event.button()==Mouse.MiddleButton:
            i=self.tabAt(event.position().toPoint())
            if i>=0:self.close_tab(i)
            return
        super().mousePressEvent(event)
        self.pane.tree.setFocus()

    def dragEnterEvent(self,event):
        if destination(event.mimeData()):
            event.setDropAction(Qt.DropAction.CopyAction);event.accept()

    dragMoveEvent=dragEnterEvent

    def dropEvent(self,event):
        path=destination(event.mimeData())
        if path:
            event.setDropAction(Qt.DropAction.CopyAction);event.accept()
            self.open(path)
