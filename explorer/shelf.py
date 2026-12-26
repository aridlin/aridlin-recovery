"""A temporary drag source, never a staging directory."""
from pathlib import Path

from PyQt6.QtCore import QMimeData, Qt, QUrl
from PyQt6.QtGui import QCursor, QDrag, QShortcut, QKeySequence
from PyQt6.QtWidgets import QApplication, QHBoxLayout, QVBoxLayout, QWidget
from components import label
from navigation import destination, FOLDER_MIME
from fileview import Tree, icon
from instruments import Key, bg, cream, leaf, line

Mouse = Qt.MouseButton


def payload(paths):
    data = QMimeData()
    data.setUrls([QUrl.fromLocalFile(str(p)) for p in paths])
    return data


def local_files(data):
    return [Path(url.toLocalFile()) for url in data.urls() if url.isLocalFile() and url.toLocalFile()]


def drag(widget, paths):
    action = QDrag(widget)
    action.setMimeData(payload(paths))
    action.setPixmap(icon('folder' if paths[0].is_dir() else 'file').pixmap(32, 32))
    # The X11 target can ask for text/uri-list after exec returns. Qt owns
    # the drag until the target is finished. Its parent must outlive the shelf.
    return action.exec(Qt.DropAction.CopyAction)


class ExplorerTree(Tree):
    def mousePressEvent(self, event):
        if event.button() == Mouse.MiddleButton:
            event.accept()
            return
        if event.button() == Mouse.LeftButton and event.buttons() & Mouse.MiddleButton:
            idx = self.indexAt(event.position().toPoint())
            if idx.isValid():
                if not self.selectionModel().isSelected(idx):
                    self.setCurrentIndex(idx.siblingAtColumn(0))
                self.pane.owner.activate(self.pane)
                self.pane.owner.float_selection()
            event.accept()
            return
        super().mousePressEvent(event)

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
