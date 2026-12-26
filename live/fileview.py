"""Dual-pane layout, controls and navigation shared by both file models."""
from functools import lru_cache
from PyQt6.QtCore import Qt, pyqtSignal
from PyQt6.QtGui import QIcon, QKeySequence, QPainter, QPixmap, QShortcut
from PyQt6.QtWidgets import (QHBoxLayout, QLabel, QLineEdit, QMessageBox,
    QSplitter, QSizePolicy, QTreeView, QVBoxLayout)
from dumbass import contours
from pressmenu import PressMenu
from pressdialog import PressDialog
from instruments import Frame, Key, drawicon, font, leaf


def rendered_icon(draw):
    # Render each physical size directly, including common fractional desktop scales.
    result = QIcon()
    for size in (16,18,20,22,24,27,30,32,36,40,44,48,54,60,64,72,80,96,128):
        pic = QPixmap(size,size)
        pic.fill(Qt.GlobalColor.transparent)
        painter = QPainter(pic)
        painter.scale(size/24,size/24)
        draw(painter)
        painter.end()
        result.addPixmap(pic)
    return result


@lru_cache(maxsize=64)
def icon(kind):
    return rendered_icon(lambda p:drawicon(p,kind,0,0,24,leaf))


class Tree(QTreeView):
    activatedPane = pyqtSignal()

    def paintEvent(self, event):
        super().paintEvent(event)
        count = self.model().rowCount(self.rootIndex())
        if count and self.indexAt(self.viewport().rect().bottomLeft()).isValid():
            return
        y = self.visualRect(self.model().index(count-1,0,self.rootIndex())).bottom()+1 if count else 0
        w,h = self.viewport().width(), self.viewport().height()
        if h-y < 60:
            return
        painter = QPainter(self.viewport())
        # Feather the print into empty space, keeping filenames unobstructed.
        top = max(y,h-268)
        span = min(440,w)
        pattern = contours(span,268,leaf,self.phase)
        for offset in range(0,h-top,8):
            painter.setOpacity(.22*min(1,offset/135))
            painter.setClipRect(0,top+offset,w,8)
            painter.drawPixmap(w-span,h-268,pattern)
        painter.end()

    def focusInEvent(self, event):
        super().focusInEvent(event)
        self.activatedPane.emit()


class FileView(Frame):
    def __init__(self, source, destination):
        super().__init__()
        self.setWindowTitle('Aridlin Files')
        self.clip = []
        self.move_clip = False
        self.job = None
        box = QVBoxLayout(self)
        box.setContentsMargins(29,12,29,12)
        top = QHBoxLayout()
        top.setContentsMargins(55,0,0,0)
        self.title = title = QLabel('FILES')
        title.setFont(font(32,True,True))
        top.addWidget(title)
        top.addStretch(2)
        self.bars=[]
        for name, kind, fn in [('PLACES','folder',self.locations),('SHELL','terminal',self.shell),('DISKS','disk',self.disks),
                               ('REFRESH','reload',self.refresh),('CLOSE','close',self.close)]:
            key=Key(name,fn,kind,mini=True)
            key.setAccessibleName(name)
            key.setToolTip(name.title())
            key.setSizePolicy(QSizePolicy.Policy.Ignored,QSizePolicy.Policy.Fixed)
            self.bars.append(key)
            top.addWidget(key,1)
        self.navigation = tuple(self.bars)
        box.addLayout(top)
        box.addSpacing(28)
        split = QSplitter()
        self.panes = [self.paneType(self,source,'01'),self.paneType(self,destination,'02')]
        for pane in self.panes:
            split.addWidget(pane)
        split.setChildrenCollapsible(False)
        split.setHandleWidth(12)
        box.addWidget(split,1)
        self.status = QLabel()
        self.status.setFixedHeight(18)
        self.status.setFont(font(13,True))
        self.status.setStyleSheet("color:#86ee76")
        self.status.setTextFormat(Qt.TextFormat.PlainText)
        box.addWidget(self.status)
        box.addSpacing(15)
        self.actions = [
            ('Open','open','Return',self.launch),
            ('Nvim','edit','F4',self.edit),
            ('Copy','copy','Ctrl+C',lambda:self.copy(False)),
            ('Cut','cut','Ctrl+X',lambda:self.copy(True)),
            ('Paste','paste','Ctrl+V',self.paste),
            ('Rename','rename','F2',self.rename),
            ('Folder','plus','Ctrl+Shift+N',lambda:self.new(True)),
            ('File','file','Ctrl+N',lambda:self.new(False)),
            ('Delete','delete','Delete',self.delete)]
        bar = QHBoxLayout()
        bar.setSpacing(5)
        for label, kind, shortcut, fn in self.actions:
            key = Key(label.upper(),fn,kind,mini=True)
            key.setToolTip(label+'   '+shortcut)
            key.setAccessibleName(label.upper())
            key.setSizePolicy(QSizePolicy.Policy.Ignored,QSizePolicy.Policy.Fixed)
            self.bars.append(key)
            bar.addWidget(key)
            if shortcut != 'Return':
                for pane in self.panes:
                    sc = QShortcut(QKeySequence(shortcut),pane.tree,activated=fn)
                    sc.setContext(Qt.ShortcutContext.WidgetShortcut)
        box.addLayout(bar)
        QShortcut(QKeySequence('Ctrl+Alt+T'),self,activated=self.shell)
        QShortcut(QKeySequence('F5'),self,activated=self.refresh)
        QShortcut(QKeySequence('Ctrl+L'),self,activated=self.address)
        QShortcut(QKeySequence('Alt+Up'),self,activated=lambda:self.active.go(self.active.cwd.parent))
        QShortcut(QKeySequence('Alt+Left'),self,activated=lambda:self.active.back())
        QShortcut(QKeySequence('Escape'),self,activated=self.close)
        QShortcut(QKeySequence('F6'),self,activated=self.switchPane)
        for pane in self.panes:
            for sequence in ('Shift+F10','Menu'):
                menu=QShortcut(QKeySequence(sequence),pane.tree,activated=self.contextMenu)
                menu.setContext(Qt.ShortcutContext.WidgetShortcut)
        self.activate(self.panes[0])
        self.active.tree.setFocus()

    def switchPane(self):
        other=self.panes[int(self.active is self.panes[0])]
        other.tree.setFocus()

    def contextMenu(self):
        tree=self.active.tree
        point=tree.visualRect(tree.currentIndex()).center()
        self.menu(tree.viewport().mapToGlobal(point))

    def activate(self, pane):
        self.active = pane
        for p in getattr(self,'panes',[]):
            p.strip.update()
            p.tree.setProperty('activePane',p is pane)
            p.tree.setStyleSheet('QTreeView {border:1px solid transparent}')

    def address(self):
        self.active.path.setFocus()
        self.active.path.selectAll()

    def warn(self, text):
        dialog = QMessageBox(QMessageBox.Icon.Warning,'Files','',parent=self)
        dialog.setTextFormat(Qt.TextFormat.PlainText)
        dialog.setText(text)
        dialog.exec()

    def locations(self):
        menu = PressMenu(self, 'PLACES')
        page = menu
        screen = self.active.screen().availableGeometry()
        # Leave room for the header, bottom trim and last navigation row.
        limit = max(4, (screen.height()-145)//34)
        destinations = list(self.places(self.active))
        for i, (name, kind, path) in enumerate(destinations):
            if i and i % limit == 0 and i+1 < len(destinations):
                more = PressMenu(page, 'More places')
                more.setIcon(icon('folder'))
                page.addMenu(more)
                page = more
            title = page.fontMetrics().elidedText(name,Qt.TextElideMode.ElideMiddle,screen.width()//2-80)
            action = page.addAction(icon(kind),title.replace('&','&&'),lambda checked=False,p=path:self.active.go(p))
            if title != name:
                page.setToolTipsVisible(True)
                action.setToolTip(str(path))
        menu.exec(self.active.tree.mapToGlobal(self.active.tree.rect().topLeft()))
        menu.deleteLater()

    def menu(self, pos):
        selected = self.active.selected()
        target = selected[0] if selected else self.active.cwd
        heading = target.name or '/'
        symbol = 'folder' if self.isFolder(target) else 'file'
        if len(selected) > 1:
            heading, symbol = f'{len(selected)} SELECTED', 'copy'
        menu = PressMenu(self, heading, symbol)
        for label, kind, shortcut, fn in self.actions:
            if kind in ('copy','rename','delete'):
                menu.addSeparator()
            title = 'New '+label.lower() if kind in ('plus','file') else label
            action = menu.addAction(icon(kind),title+'\t'+shortcut,fn)
            if kind == 'paste':
                action.setEnabled(bool(self.clip))
                replace = menu.addAction(icon('reload'), 'Replace', lambda: self.replace(target))
                replace.setEnabled(
                    len(selected) == 1 and not self.move_clip and len(self.clip) == 1
                    and self.canReplace(target)
                    and self.canReplace(self.clip[0])
                    and target != self.clip[0])
            elif kind in ('open', 'edit', 'rename'):
                action.setEnabled(len(selected) == 1 and (kind != 'edit' or self.isFile(target)))
            elif kind not in ('plus','file'):
                action.setEnabled(bool(selected))
        menu.addSeparator()
        menu.addAction(icon('terminal'),'Shell here\tCtrl+Alt+T',self.shell)
        menu.addAction(icon('folder'),'Places',self.locations)
        menu.addAction(icon('reload'),'Refresh\tF5',self.refresh)
        menu.exec(pos)
        menu.deleteLater()

    def one(self):
        paths = self.active.selected()
        if len(paths)==1:
            return paths[0]
        self.warn('Select one item.')

    def launch(self):
        path = self.one()
        if path:
            self.open(path)

    def edit(self):
        path = self.one()
        if path:
            self.editor(path)

    def resizeEvent(self,event):
        super().resizeEvent(event)
        if not hasattr(self,'bars'):return
        width,height = self.width(),self.height()
        self.title.setFont(font(24 if width<620 else 32,True,True))
        self.title.setVisible(width>=460)
        for button in self.bars:
            button.setText('' if width<900 else button.accessibleName())
        for button in self.navigation:
            button.setMaximumWidth(50 if width<900 else 16777215)
        for pane in self.panes:
            # A third tiled window can leave less than 400 px of height.
            # Keep paths, file rows and actions usable at that size.
            pane.strip.setVisible(height>=516)
            pane.info.setVisible(height>=440 and width>=560)
            pane.capacity.setVisible(height>=440 and width>=810)
            pane.tree.setColumnHidden(1,width<770)
            pane.tree.header().setVisible(height>=440)

    def copy(self, move):
        paths = self.active.selected()
        if paths:
            self.clip, self.move_clip = paths, move
            self.status.setText(f'{"MOVE" if move else "COPY"}   /   {len(paths)} selected   ·   Choose a folder and paste')

    def prompt(self, title, content, action, kind):
        dialog = PressDialog(self)
        dialog.setWindowTitle(title)
        dialog.setMinimumWidth(440)
        layout = QVBoxLayout(dialog)
        layout.setContentsMargins(21,18,21,18)
        layout.setSpacing(14)
        heading = QLabel(title.upper())
        heading.setFont(font(21,True,True))
        layout.addWidget(heading)
        layout.addWidget(content)
        buttons = QHBoxLayout()
        confirm = Key(action,dialog.accept,kind)
        cancel = Key('Cancel',dialog.reject,'close')
        buttons.addWidget(confirm)
        buttons.addWidget(cancel)
        layout.addLayout(buttons)
        editing = isinstance(content,QLineEdit)
        (confirm if editing else cancel).setDefault(True)
        (content if editing else cancel).setFocus()
        accepted = dialog.exec()
        dialog.deleteLater()
        return accepted

    def name(self, title, old=''):
        field = QLineEdit(old)
        field.selectAll()
        ok = self.prompt(title, field, 'OK', 'rename' if old else 'plus')
        name = field.text()
        if not ok or name==old:
            return
        if not name or '/' in name or name in ('.','..'):
            return self.warn('Enter a single file or folder name.')
        return self.active.cwd/name

    def closeEvent(self, event):
        if self.job:
            event.ignore()
        else:
            event.accept()


FILE_STYLE = """
        QWidget {color:#f4f1d9}
        QDialog,QMenu,QMessageBox {background:#031c10}
        QTreeView,QLineEdit,QMenu,QPushButton {background:#062416;border:1px solid #216c41;padding:6px}
        QTreeView::item {height:34px;border-bottom:1px solid #0d3421;padding-left:4px}
        QTreeView::item:selected {background:#155835;color:#f4f1d9;border-bottom:1px solid #86ee76}
        QTreeView::item:hover,QMenu::item:selected,QPushButton:hover {background:#155835}
        /* Keep the console's QAbstractItemView padding out of the header viewport. */
        QHeaderView {border:none;padding:0}
        QHeaderView::section {background:#092c1a;color:#abcbab;border:none;padding:6px}
        QMenu::item {padding:8px 20px 8px 30px}
        QMenu::separator {background:#216c41;height:1px;margin:4px}
        QMenu::item:disabled {color:#628b70}
        QScrollBar {background:#031c10;width:10px;height:10px}
        QScrollBar::handle {background:#216c41}
    """
