"""A temporary drag source, never a staging directory."""
from pathlib import Path

from PyQt6.QtCore import QMimeData, QSize, Qt, QUrl, QItemSelection, QItemSelectionModel, QPoint, QTimer
from PyQt6.QtGui import QColor, QPainter, QPen, QCursor, QDrag, QShortcut, QKeySequence
from PyQt6.QtWidgets import QApplication, QHBoxLayout, QVBoxLayout, QWidget
from components import label
from navigation import destination, FOLDER_MIME
from fileview import Tree, icon
from instruments import Key, bg, cream, leaf, line

Mouse = Qt.MouseButton
Mods = Qt.KeyboardModifier
Keys = Qt.Key
Flags = QItemSelectionModel.SelectionFlag


def payload(paths):
    data = QMimeData()
    data.setUrls([QUrl.fromLocalFile(str(p)) for p in paths])
    return data


def local_files(data):
    return [Path(url.toLocalFile()) for url in data.urls() if url.isLocalFile() and url.toLocalFile()]


def drag(widget, paths):
    action = QDrag(widget)
    action.setMimeData(payload(paths))
    action.setPixmap(icon('folder' if paths[0].is_dir() else 'file').pixmap(QSize(32,32),widget.devicePixelRatioF()))
    # The X11 target can ask for text/uri-list after exec returns. Qt owns
    # the drag until the target is finished. Its parent must outlive the shelf.
    return action.exec(Qt.DropAction.CopyAction)


class ExplorerTree(Tree):
    def __init__(self):
        super().__init__()
        self.setSelectionBehavior(self.SelectionBehavior.SelectRows)
        self.pending_all=False
        self.edge=QTimer(self)
        self.edge.setInterval(55)
        self.edge.timeout.connect(self.scroll_drag)
        self.anchor=self.extent=-1
        self.base=None
        self.origin=None
        self.sweeping=False

    def reset_gesture(self):
        self.origin=None
        self.sweeping=False
        self.edge.stop()

    def reset_selection(self):
        self.reset_gesture()
        self.cancel_all()
        self.anchor=self.extent=-1
        self.base=None

    def choose(self,row,modifiers=Qt.KeyboardModifier.NoModifier,keyboard=False):
        self.cancel_all()
        if not 0<=row<self.model().rowCount():return
        sel=self.selectionModel()
        index=self.model().index(row,0)
        old=self.currentIndex().row()
        shift=bool(modifiers & Mods.ShiftModifier)
        ctrl=bool(modifiers & Mods.ControlModifier)
        if shift:
            # A range extension always starts with the same snapshot. Reversing
            # direction can then shrink the range without losing other picks.
            if self.extent!=old or self.anchor<0:
                self.anchor=max(0,old)
                self.base=None
            if self.base is None or self.additive!=ctrl:
                self.additive=ctrl
                self.base=sel.selection() if ctrl else QItemSelection()
            a,b=sorted((self.anchor,row))
            block=QItemSelection(self.model().index(a,0),self.model().index(b,self.model().columnCount()-1))
            if self.base:
                block.merge(self.base,Flags.Select)
            sel.select(block,Flags.ClearAndSelect)
        else:
            self.anchor=row
            self.base=None
            if not ctrl:sel.select(index,Flags.ClearAndSelect|Flags.Rows)
            elif not keyboard:sel.select(index,Flags.Toggle|Flags.Rows)
        self.extent=row
        sel.setCurrentIndex(index,Flags.NoUpdate)
        if keyboard:self.scrollTo(index)

    def step(self,delta,modifiers):
        row=self.currentIndex().row()
        count=self.model().rowCount()
        self.choose(max(0,min(count-1,row+delta if row>=0 else 0)),modifiers,True)

    def cancel_all(self):
        if self.pending_all:
            self.pending_all=False
            model=self.model()
            model.goal=max(18,len(model.rows))
            self.pane.stats()

    def complete_all(self):
        if self.pending_all and not self.model().has_more:
            self.pending_all=False
            self.selectAll()
            self.pane.stats()

    def deselect(self):
        self.reset_selection()
        self.clearSelection()

    def selectAll(self):
        model=self.model()
        if model.mixed and model.has_more:
            # Never let Copy or Delete act on just the first page of thumbnails.
            self.pending_all=True
            self.clearSelection()
            model.want=None
            model.goal=len(model.candidates)
            model.collect.start(1)
            self.pane.info.setText('SELECTING ALL…   /   ESC TO CANCEL')
            return
        self.base=None
        self.anchor=self.extent=self.currentIndex().row()
        super().selectAll()

    def keyPressEvent(self,event):
        k,mods=event.key(),event.modifiers()
        if mods & (Mods.AltModifier|Mods.MetaModifier):
            return super().keyPressEvent(event)
        count=self.model().rowCount()
        if k in (Keys.Key_Up,Keys.Key_Down):
            self.step(1 if k==Keys.Key_Down else -1,mods)
        elif k in (Keys.Key_Home,Keys.Key_End):
            self.choose(0 if k==Keys.Key_Home else count-1,mods,True)
        elif k in (Keys.Key_PageUp,Keys.Key_PageDown):
            action=self.CursorAction.MovePageUp if k==Keys.Key_PageUp else self.CursorAction.MovePageDown
            self.choose(self.moveCursor(action,mods).row(),mods,True)
        elif k==Keys.Key_Space and mods & Mods.ControlModifier:
            if not event.isAutoRepeat():self.choose(max(0,self.currentIndex().row()),Mods.ControlModifier)
        elif k==Keys.Key_A and mods & Mods.ControlModifier:
            if mods & Mods.ShiftModifier:
                self.deselect()
            else:self.selectAll()
        elif mods==Mods.NoModifier and k==Keys.Key_Left:
            self.pane.go(self.pane.cwd.parent)
        elif mods==Mods.NoModifier and k==Keys.Key_Right:
            index=self.currentIndex()
            if index.isValid() and self.model().rows[index.row()].folder:self.pane.open_current()
        else:return super().keyPressEvent(event)
        event.accept()

    def paintEvent(self,event):
        super().paintEvent(event)
        current=self.currentIndex()
        if not self.hasFocus() or not current.isValid():return
        box=self.visualRect(current)
        if not box.intersects(self.viewport().rect()):return
        p=QPainter(self.viewport())
        color=QColor(leaf)
        # A separate cursor remains visible when Ctrl moves off a checked row.
        p.setPen(QPen(color,1,Qt.PenStyle.DashLine))
        if self.sweeping or not self.selectionModel().isSelected(current):
            p.drawRect(2,box.top()+2,self.viewport().width()-5,box.height()-5)
        p.fillRect(1,box.center().y()-8,4,16,color)
        p.end()

    def mousePressEvent(self,event):
        self.reset_gesture()
        point=event.position().toPoint()
        idx=self.indexAt(point)
        if event.button()==Mouse.MiddleButton:
            event.accept()
            return
        if event.button()!=Mouse.LeftButton:
            return super().mousePressEvent(event)
        self.setFocus()
        if event.buttons() & Mouse.MiddleButton:
            if idx.isValid():
                if not self.selectionModel().isSelected(idx):self.choose(idx.row())
                self.pane.owner.activate(self.pane)
                self.pane.owner.float_selection()
            event.accept()
            return
        self.cancel_all()
        self.origin=point
        self.pointer=point
        self.pressed_row=idx.row()
        self.mods=event.modifiers()
        self.carry=(idx.isValid() and self.selectionModel().isSelected(idx) and
                    self.mods==Mods.NoModifier and point.x()>=36)
        if not self.carry:
            if idx.isValid():self.choose(idx.row(),self.mods)
            else:
                self.anchor=self.extent=-1
                self.base=None
                if not self.mods & Mods.ControlModifier:self.clearSelection()
        event.accept()

    def mouseDoubleClickEvent(self,event):
        self.reset_gesture()
        index=self.indexAt(event.position().toPoint())
        if event.button()==Mouse.LeftButton and index.isValid():
            self.choose(index.row())
            self.pane.open_current()
        else:super().mouseDoubleClickEvent(event)

    def mouseMoveEvent(self,event):
        if self.origin is None or not event.buttons() & Mouse.LeftButton:
            return super().mouseMoveEvent(event)
        self.pointer=event.position().toPoint()
        if not self.sweeping and (self.pointer-self.origin).manhattanLength()<QApplication.startDragDistance():
            return
        if self.carry:
            self.reset_gesture()
            self.startDrag(Qt.DropAction.CopyAction)
            return
        self.sweeping=True
        if self.pressed_row<0 and self.anchor<0:
            self.anchor=self.model().rowCount()-1
            self.extent=self.currentIndex().row()
            self.base=None
        self.sweep_to_pointer()
        event.accept()

    def sweep_to_pointer(self):
        y=self.pointer.y()
        h=self.viewport().height()
        if y<20 or y>h-20:
            if not self.edge.isActive():self.edge.start()
        else:self.edge.stop()
        index=self.indexAt(QPoint(2,max(0,min(h-1,y))))
        if self.pressed_row<0 and not index.isValid():return
        row=index.row() if index.isValid() else self.model().rowCount()-1
        if row!=self.extent or self.pressed_row<0:
            self.choose(row,self.mods|Mods.ShiftModifier)

    def focusOutEvent(self,event):
        self.reset_gesture()
        super().focusOutEvent(event)

    def scroll_drag(self):
        bar=self.verticalScrollBar()
        delta=bar.singleStep() if not self.model().mixed else 28
        bar.setValue(bar.value()+(-delta if self.pointer.y()<20 else delta))
        self.sweep_to_pointer()

    def mouseReleaseEvent(self,event):
        if event.button()==Mouse.LeftButton and self.origin is not None:
            if self.carry:self.choose(self.pressed_row)
            self.reset_gesture()
            self.viewport().update()
            event.accept()
            return
        super().mouseReleaseEvent(event)

    def startDrag(self, actions):
        paths = self.pane.selected()
        if paths:
            drag(self, paths)

    def dragEnterEvent(self, event):
        if event.mimeData().hasFormat(FOLDER_MIME) and destination(event.mimeData()):
            event.acceptProposedAction()
        elif local_files(event.mimeData()) and event.possibleActions() & Qt.DropAction.CopyAction:
            event.setDropAction(Qt.DropAction.CopyAction)
            event.accept()
        else:
            event.ignore()

    dragMoveEvent = dragEnterEvent

    def dropEvent(self, event):
        self.dragEnterEvent(event)
        if event.isAccepted():
            self.pane.owner.activate(self.pane)
            if event.mimeData().hasFormat(FOLDER_MIME):
                self.pane.go(destination(event.mimeData()))
            else:
                self.pane.owner.receive(local_files(event.mimeData()))


class Handle(Key):
    def __init__(self, shelf):
        super().__init__('DRAG FILES', shelf.copy, 'open', primary=True)
        self.shelf = shelf
        self.setToolTip('Drag into another app, or press Enter to copy')
        self.setCursor(Qt.CursorShape.OpenHandCursor)
        self.origin = None

    def mousePressEvent(self, event):
        if event.button() == Mouse.LeftButton:
            self.origin = event.position().toPoint()
        super().mousePressEvent(event)

    def mouseMoveEvent(self, event):
        if (self.origin is not None and event.buttons() & Mouse.LeftButton
                and (event.position().toPoint()-self.origin).manhattanLength() >= QApplication.startDragDistance()):
            self.origin = None
            self.setDown(False)
            if drag(self.shelf.owner, self.shelf.paths) == Qt.DropAction.CopyAction:
                self.shelf.close()
            return
        super().mouseMoveEvent(event)


class Shelf(QWidget):
    def __init__(self, owner, paths):
        super().__init__(None, Qt.WindowType.Window | Qt.WindowType.FramelessWindowHint |
                         Qt.WindowType.WindowStaysOnTopHint)
        self.owner, self.paths = owner, paths
        self.setWindowTitle('Aridlin Files • Drag')
        self.setAttribute(Qt.WidgetAttribute.WA_DeleteOnClose)
        self.setObjectName('shelf')
        self.setStyleSheet(f'#shelf {{background:{bg};border:2px solid {leaf}}}')
        self.setFixedSize(312, 156)
        layout = QVBoxLayout(self)
        layout.setContentsMargins(14, 10, 14, 12)
        top = label(f'ARIDLIN    /    {len(paths):02} SELECTED', 12, leaf)
        top.setCursor(Qt.CursorShape.SizeAllCursor)
        top.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents)
        layout.addWidget(top)
        title = label('', 15, cream)
        title.setText(title.fontMetrics().elidedText(paths[0].name, Qt.TextElideMode.ElideMiddle, 276))
        title.setToolTip('\n'.join(str(p) for p in paths[:10]))
        layout.addWidget(title)
        layout.addWidget(Handle(self))
        buttons = QHBoxLayout()
        buttons.addWidget(Key('COPY', self.copy, 'copy', mini=True))
        buttons.addWidget(Key('RESTORE', self.close, 'back', mini=True))
        layout.addLayout(buttons)
        for key, fn in [('Esc', self.close), ('Ctrl+C', self.copy)]:
            QShortcut(QKeySequence(key), self, activated=fn)

    def park(self):
        screen = QApplication.screenAt(QCursor.pos()) or self.owner.screen()
        area = screen.availableGeometry()
        self.setScreen(screen)
        self.move(area.right()-self.width()-18, area.center().y()-self.height()//2)
        self.show()
        self.raise_()
        self.activateWindow()
        self.owner.hide()

    def mousePressEvent(self, event):
        if event.button() == Mouse.LeftButton:
            self.windowHandle().startSystemMove()

    def copy(self):
        QApplication.clipboard().setMimeData(payload(self.paths))
        self.close()

    def closeEvent(self, event):
        self.owner.shelf = None
        self.owner.show()
        self.owner.raise_()
        self.owner.activateWindow()
        super().closeEvent(event)
