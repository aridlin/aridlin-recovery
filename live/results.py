"""Read-only renderers for the existing inspection output formats."""
import html
import json
import re
from PyQt6.QtCore import Qt, QSize, QEvent, QItemSelectionModel, pyqtSignal
from PyQt6.QtGui import QColor, QPen, QPainter
from PyQt6.QtWidgets import (QFrame, QLabel, QListView, QListWidget, QListWidgetItem,
                             QScrollArea, QStyle, QStyledItemDelegate, QVBoxLayout, QWidget)
from fields import frame
from dumbass import contours
from instruments import Key, bg, cream, dark, drawicon, font, leaf, line, mint, poly

ACCOUNT = re.compile(r'([0-9A-F]{8})   (.+)   /   ((?:enabled|disabled)(?:; locked)?(?:; online-linked markers)?)(   /   Administrators)?')


def parse_accounts(text):
    """Only substitute a grid if all rows and both totals can be accounted for."""
    before, marker, body = text.partition('LOCAL ACCOUNTS  /  ')
    if not marker:
        return None
    lines = body.splitlines()
    users = []
    for row in lines[1:]:
        match = ACCOUNT.fullmatch(row)
        if match:
            rid,name,state,admin = match.groups()
            users.append((rid,name,state,bool(admin)))
        elif row == 'No local accounts found.':
            continue
        elif row == f'{len(users)} local accounts, {sum(user[3] for user in users)} in Administrators.':
            return before.strip(),row,users
        else:
            return None
    return None


def label(text,color=cream,size=13):
    item = QLabel(text)
    item.setTextFormat(Qt.TextFormat.PlainText)
    item.setFont(font(size,True))
    item.setWordWrap(True)
    item.setStyleSheet('color:'+color)
    item.setTextInteractionFlags(Qt.TextInteractionFlag.TextSelectableByMouse)
    return item


class TilePainter(QStyledItemDelegate):
    def __init__(self,parent):
        super().__init__(parent)

    def sizeHint(self,option,index):
        return self.parent().gridSize()

    def paint(self,p,option,index):
        rid,name,state,admin = index.data(Qt.ItemDataRole.UserRole)
        p.save()
        p.translate(option.rect.topLeft())
        w,h = option.rect.width()-7,option.rect.height()-7
        selected = bool(option.state & QStyle.StateFlag.State_Selected)
        focused = bool(option.state & QStyle.StateFlag.State_HasFocus)
        hot = focused or bool(option.state & QStyle.StateFlag.State_MouseOver)
        enabled = state.startswith('enabled')
        tint = leaf if enabled else mint
        ink = QColor(tint)
        p.setPen(QPen(QColor(cream if focused else leaf if hot or selected else line), 2 if selected else 1))
        p.setBrush(QColor('#11472a' if selected else '#0d3921' if hot else dark))
        p.drawPolygon(poly([(1,1),(w-17,1),(w-1,17),(w-1,h-1),(1,h-1)]))
        p.fillRect(1,1,4,h-2,QColor(leaf) if selected else ink)
        if selected:
            p.setPen(Qt.PenStyle.NoPen)
            p.setBrush(QColor(leaf))
            p.drawPolygon(poly([(w-39,2),(w-18,2),(w-2,18),(w-2,32),(w-32,32),(w-39,25)]))
            p.setRenderHint(QPainter.RenderHint.Antialiasing)
            p.setPen(QPen(QColor(bg),3))
            p.drawPolyline(poly([(w-30,17),(w-25,22),(w-15,12)]))
            p.setRenderHint(QPainter.RenderHint.Antialiasing,False)
        # Keep the full RID clear of the action button in a narrow split.
        x = 12
        if w >= 248:
            p.setOpacity(.9 if enabled else .35)
            p.drawPixmap(5,2,contours(54,h-4,tint,int(rid,16)%17*.29))
            p.setOpacity(1)
            p.setPen(Qt.PenStyle.NoPen)
            p.setBrush(QColor(leaf if selected else bg))
            p.drawPolygon(poly([(9,14),(51,14),(51,49),(43,57),(9,57)]))
            p.setFont(font(24,True,True))
            p.setPen(QColor(bg) if selected else ink)
            p.drawText(9,14,42,43,Qt.AlignmentFlag.AlignCenter,name[:1].upper())
            drawicon(p,'verify' if admin else 'user',19,65,21,cream)
            x = 69
        p.setPen(QColor(cream))
        p.setFont(font(18,True,True))
        p.drawText(x,24,p.fontMetrics().elidedText(name,Qt.TextElideMode.ElideRight,w-x-44))
        p.setFont(font(12,True))
        p.setPen(ink)
        p.drawText(x,44,'Administrators' if admin else 'Local account')
        flags = state.split('; ')
        p.setFont(font(11,True))
        p.setPen(QColor('#ffb6a9' if 'locked' in flags else tint))
        p.drawText(x,63,'  /  '.join(flag.upper() for flag in flags if not flag.startswith('online')))
        if 'online-linked markers' in flags:
            p.drawText(x,79,'ONLINE-LINKED MARKERS')
        p.setPen(QColor(mint))
        if self.parent().actions_enabled:
            p.drawText(x,h-28,'RID')
            p.setFont(font(12,True))
            p.drawText(x,h-12,rid)
        else:
            p.drawText(x,98,'RID   '+rid)
        p.restore()


class AccountTiles(QListWidget):
    actionRequested = pyqtSignal(tuple)

    def __init__(self,users,on_action=None):
        super().__init__()
        self.setAccessibleName('Local accounts')
        self.setMinimumWidth(220)
        self.setSelectionMode(QListWidget.SelectionMode.SingleSelection)
        self.setMouseTracking(True)
        self.actions_enabled = on_action is not None
        if self.actions_enabled:
            self.actionRequested.connect(on_action)
            self.setAccessibleDescription('Select an account with Space or the arrow keys. Press Enter for actions.')
        self.setViewMode(QListView.ViewMode.IconMode)
        self.setMovement(QListView.Movement.Static)
        self.setResizeMode(QListView.ResizeMode.Adjust)
        self.setVerticalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOn)
        self.setVerticalScrollMode(QListView.ScrollMode.ScrollPerPixel)
        self.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        self.setStyleSheet('QListWidget{padding:0;border:0;background:#031c10;outline:0}')
        self.setUniformItemSizes(True)
        self.setItemDelegate(TilePainter(self))
        for user in users:
            rid,name,state,admin = user
            item = QListWidgetItem(name)
            item.setData(Qt.ItemDataRole.UserRole,user)
            desc = f'{name}   /   RID {rid}   /   {state}' + ('   /   Administrators' if admin else '')
            item.setData(Qt.ItemDataRole.AccessibleTextRole,desc)
            item.setToolTip("<p>"+html.escape(desc)+"</p>")
            self.addItem(item)
            if self.actions_enabled:
                # Use a real button so assistive tools can identify the action and its account.
                button = Key('ACTIONS',lambda target=item: self._activate(target),'settings',mini=True)
                button.setAccessibleName(f'Actions for {name}, RID {rid}')
                button.setFocusPolicy(Qt.FocusPolicy.NoFocus)
                button.setFixedSize(104,36)
                holder = QWidget()
                holder.setMouseTracking(True)
                layout = QVBoxLayout(holder)
                layout.setContentsMargins(0,0,14,14)
                layout.addWidget(button,0,Qt.AlignmentFlag.AlignBottom | Qt.AlignmentFlag.AlignRight)
                self.setItemWidget(item,holder)

    def selected_user(self):
        chosen = self.selectedItems()
        return chosen[0].data(Qt.ItemDataRole.UserRole) if chosen else None

    def _activate(self,item):
        self.setCurrentItem(item,QItemSelectionModel.SelectionFlag.ClearAndSelect)
        self.setFocus()
        self.actionRequested.emit(self.selected_user())

    def keyPressEvent(self,event):
        if self.count() and event.key() in (Qt.Key.Key_Home,Qt.Key.Key_End) and not event.modifiers():
            row=0 if event.key()==Qt.Key.Key_Home else self.count()-1
            self.setCurrentRow(row,QItemSelectionModel.SelectionFlag.ClearAndSelect)
            self.scrollToItem(self.item(row))
            return
        if self.actions_enabled and event.key() in (Qt.Key.Key_Return,Qt.Key.Key_Enter):
            item = self.currentItem()
            if item and item.isSelected() and not event.isAutoRepeat():
                self._activate(item)
            return
        super().keyPressEvent(event)

    def resizeEvent(self, event):
        super().resizeEvent(event)
        width = self.viewport().width()-4
        size = QSize(max(1,width//max(1,width//257)),140 if self.actions_enabled else 114)
        if self.gridSize()!=size:
            self.setGridSize(size)


def account_tiles(text,on_action=None):
    parsed = parse_accounts(text)
    if not parsed:
        return None
    warning,total,users = parsed
    panel = QWidget()
    layout = QVBoxLayout(panel)
    layout.setContentsMargins(0,0,0,0)
    layout.addWidget(label(total,leaf,15))
    if warning:
        layout.addWidget(label(warning.replace('\n',' '),'#ffd0bd',12))
    layout.addWidget(AccountTiles(users,on_action) if users else label('No local accounts found.'),1)
    return panel


class RowSheet(QWidget):
    """One print across all the rows, revealed through the highlighted band."""
    def __init__(self,rows):
        super().__init__()
        self.setMouseTracking(True)
        self.phase=sum(map(ord,rows[0][0]))%23*.21 if rows else 0
        self.active=-1
        self.column=QVBoxLayout(self)
        self.column.setSpacing(0)
        self.column.setContentsMargins(0,0,0,0)
        for i,(title,detail,color) in enumerate(rows):
            block=QWidget()
            block.setMouseTracking(True)
            block.installEventFilter(self)
            content=QVBoxLayout(block)
            content.setContentsMargins(52,15,160,15)
            content.addStretch()
            content.addWidget(label(title,color,15))
            if detail:
                content.addWidget(label(detail))
            content.addStretch()
            self.column.addWidget(block,1)

    def resizeEvent(self,event):
        gutter=min(235,self.width()//5)
        for i in range(self.column.count()):
            self.column.itemAt(i).widget().layout().setContentsMargins(50,15,gutter,15)

    def eventFilter(self,obj,event):
        if event.type()==QEvent.Type.Enter:
            self.active=self.column.indexOf(obj)
            self.update()
        if event.type()==QEvent.Type.Leave:
            self.active=-1
            self.update()
        return False

    def paintEvent(self,event):
        p=QPainter(self)
        p.fillRect(self.rect(),QColor(bg))
        w=self.width()
        end=self.column.count()-1
        if end<0:return
        h=self.column.itemAt(end).geometry().bottom()+1
        if h<=0:return
        p.fillRect(0,0,w,h,QColor(dark))
        gutter=min(235,w//5)
        pattern=contours(gutter,min(h,2048),leaf,self.phase)
        p.setOpacity(.52)
        p.drawTiledPixmap(w-gutter,0,gutter,h,pattern)
        p.setOpacity(1)
        p.setFont(font(12,True))
        for i in range(end+1):
            r=self.column.itemAt(i).geometry()
            if i==self.active:
                p.fillRect(r,QColor(25,92,55,120))
                p.save()
                p.setClipRect(r)
                p.drawTiledPixmap(w-gutter,0,gutter,h,pattern)
                p.restore()
            ink=leaf if i==self.active else mint
            p.setPen(QColor(ink))
            baseline=r.top()+self.column.itemAt(i).widget().layout().itemAt(1).geometry().top()+14
            p.drawText(14,baseline,f'{i+1:02}')
            p.fillRect(0,baseline-14,3,18,QColor(ink))
            if i<end:
                p.fillRect(14,r.bottom(),w-gutter-30,1,QColor(line))
        p.end()


def report(rows):
    view=QScrollArea()
    view.setFrameShape(QFrame.Shape.NoFrame)
    view.setWidgetResizable(True)
    view.setStyleSheet('QScrollArea {background:#031c10;border:0;padding:0}')
    view.setWidget(RowSheet(rows))
    return frame(view)


def audit_rows(text):
    records = []
    if text == 'No inspections recorded this session.':
        return report([(text,'',mint)])
    try:
        for row in reversed(text.splitlines()):
            data = json.loads(row)
            result = data['outcome']
            stamp = data['timestamp'].replace('T',' ')
            heading = data['operation'].upper()+'   /   '+result.upper()
            info = [stamp, data['volume_id'], data.get('details'),data.get('backup_id')]
            records.append((heading,'   ·   '.join(str(v) for v in info if v),
                            leaf if result=='succeeded' else mint if result=='started' else '#ffb6a9'))
    except (ValueError,TypeError,KeyError,AttributeError):
        return None
    return report(records) if records else None


def comparison(text):
    before, marker, body = text.partition('ACCESSIBILITY FILE COMPARISON  /  ')
    if not marker:
        return None
    rows = [(before.strip(),'',mint)] if before.strip() else []
    for row in body.splitlines():
        if not row:
            continue
        name, sep, status = row.partition('   /   ')
        color = leaf if status=='matches reference' else '#ffb6a9' if sep else mint
        rows.append((name,status,color))
    return report(rows)
