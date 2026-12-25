"""Aridlin dual-pane file manager for the live desktop."""
import os
import subprocess
import sys
from pathlib import Path

from PyQt6.QtCore import Qt, QDir, QStorageInfo, QThread, QEvent, pyqtSignal
from PyQt6.QtGui import (QColor, QFileSystemModel, QFontDatabase,
                         QIcon, QKeySequence, QPainter, QPixmap, QShortcut)
from PyQt6.QtWidgets import (QApplication, QFileIconProvider, QHBoxLayout,
    QLabel, QLineEdit, QMessageBox, QSplitter, QSizePolicy, QTreeView,
    QVBoxLayout, QWidget)
from dumbass import contours
from platters import Platter, volume_kind
from pressmenu import PressMenu
from pressdialog import PressDialog
import fields
from fileops import Replacement, transfer, run
from instruments import Meter, PressReveal, Frame, Key, art, drawicon, font, leaf


def icon(kind):
    pic = QPixmap(20, 20)
    pic.fill(Qt.GlobalColor.transparent)
    painter = QPainter(pic)
    painter.setRenderHint(QPainter.RenderHint.Antialiasing)
    drawicon(painter, kind, 1, 1, 18, leaf)
    painter.end()
    return QIcon(pic)


class Icons(QFileIconProvider):
    def __init__(self):
        super().__init__()
        self.folder, self.file = icon('folder'), icon('file')

    def icon(self, entry):
        if hasattr(entry, 'isDir'):
            return self.folder if entry.isDir() else self.file
        return super().icon(entry)


def roots():
    paths = {Path(v.rootPath()) for v in QStorageInfo.mountedVolumes()
             if v.isReady() and (bytes(v.device()).startswith(b'/dev/')
                                 or v.rootPath().startswith(('/run/media/', '/run/arid-readonly/')))}
    return sorted(paths)


def places(pane):
    home = Path.home()
    yield 'Home', 'folder', home
    yield 'Root', 'disk', Path('/')
    for label, sub in [('Downloads','Downloads'), ('Documents','Documents'), ('Desktop','Desktop')]:
        if (home/sub).is_dir():
            yield label, 'folder', home/sub
    drives = roots()
    for drive in drives:
        if drive != Path('/'):
            kind = volume_kind(drive)
            yield str(drive), 'win' if kind == 'winusb' else kind, drive
    for drive in sorted(drives, key=lambda d: d not in (pane.cwd, *pane.cwd.parents)):
        if not (drive/'Windows').is_dir():
            continue
        for sub in ('Windows','Windows/System32','Users','ProgramData','Program Files'):
            if (drive/sub).is_dir():
                yield f'{Path(sub).name}   ·   {drive.name}', 'win', drive/sub
        try:
            for profile in sorted((drive/'Users').iterdir()):
                data = profile/'AppData'
                if not profile.is_symlink() and data.is_dir():
                    yield f'AppData   ·   {profile.name}   ·   {drive.name}', 'user', data
        except OSError:
            continue


class Job(QThread):
    error = ''
    def __init__(self, work):
        super().__init__()
        self.work = work

    def run(self):
        try:
            self.work()
        except Exception as exc:
            self.error = str(exc)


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


class Pane(QWidget):
    def __init__(self, owner, initial, number):
        super().__init__()
        self.owner = owner
        self.cwd = Path.home()
        self.previous = []
        box = QVBoxLayout(self)
        box.setContentsMargins(0,0,0,0)
        nav = QHBoxLayout()
        self.volume = ''
        self.strip = Platter(self,number)
        box.addWidget(self.strip)
        for label, kind, action in [('Back','back',self.back),('Up','up',lambda:self.go(self.cwd.parent))]:
            key = Key('',action,kind,mini=True)
            key.setFixedWidth(41)
            key.setToolTip(label)
            key.setAccessibleName(label)
            nav.addWidget(key)
        self.path = QLineEdit()
        self.path.installEventFilter(self)
        self.path.returnPressed.connect(lambda:self.go(Path(self.path.text()).expanduser()))
        nav.addWidget(self.path,1)
        box.addLayout(nav)
        self.tree = Tree()
        self.tree.phase = int(number)*1.6
        fields.frame(self.tree)
        self.model = QFileSystemModel(self)
        self.provider = Icons()
        self.model.setIconProvider(self.provider)
        self.model.setFilter(QDir.Filter.AllEntries | QDir.Filter.NoDotAndDotDot |
                             QDir.Filter.Hidden | QDir.Filter.System)
        self.tree.setModel(self.model)
        self.tree.setRootIsDecorated(False)
        self.tree.setItemsExpandable(False)
        self.tree.setSelectionMode(QTreeView.SelectionMode.ExtendedSelection)
        self.tree.setEditTriggers(QTreeView.EditTrigger.NoEditTriggers)
        self.tree.setSortingEnabled(True)
        self.tree.sortByColumn(0, Qt.SortOrder.AscendingOrder)
        self.tree.hideColumn(2)
        self.tree.hideColumn(3)
        self.tree.header().setStretchLastSection(False)
        self.tree.header().setSectionResizeMode(0,self.tree.header().ResizeMode.Stretch)
        self.tree.setColumnWidth(1,94)
        self.tree.activated.connect(lambda idx:owner.open(self.model.filePath(idx)))
        self.tree.activatedPane.connect(lambda:owner.activate(self))
        self.tree.setContextMenuPolicy(Qt.ContextMenuPolicy.CustomContextMenu)
        self.tree.customContextMenuRequested.connect(self.context)
        self.tree.selectionModel().selectionChanged.connect(self.stats)
        box.addWidget(self.tree,1)
        self.info = QLabel()
        self.info.setFont(font(12,True))
        self.info.setStyleSheet('color:#abcbab')
        row = QHBoxLayout()
        row.addWidget(self.info)
        self.capacity = Meter()
        row.addWidget(self.capacity,1)
        box.addLayout(row)
        self.go(initial,False)

    def eventFilter(self, obj, event):
        if obj is self.path and event.type() == QEvent.Type.FocusIn:
            self.owner.activate(self)
        return super().eventFilter(obj, event)

    def context(self, pos):
        self.owner.activate(self)
        idx = self.tree.indexAt(pos)
        if not idx.isValid():
            self.tree.clearSelection()
        elif not self.tree.selectionModel().isSelected(idx):
            self.tree.setCurrentIndex(idx)
        self.owner.menu(self.tree.viewport().mapToGlobal(pos))

    def selected(self):
        return [Path(self.model.filePath(idx)) for idx in self.tree.selectionModel().selectedRows()]

    def stats(self):
        vol = QStorageInfo(str(self.cwd))
        mode = 'READ ONLY' if vol.isReadOnly() else f'{vol.bytesAvailable()/2**30:.1f} GiB free'
        self.volume = bytes(vol.fileSystemType()).decode(errors='replace').upper()
        if vol.bytesTotal()>0:
            self.volume += f'   /   {vol.bytesTotal()/2**30:.1f} GiB'
            self.capacity.set(1-vol.bytesAvailable()/vol.bytesTotal())
        self.strip.setVolume(vol)
        self.info.setText(f'{len(self.selected()):02} SELECTED    /    {mode}    ')

    def go(self, path, remember=True):
        target = Path(os.path.abspath(self.cwd/path))
        self.path.setText(str(self.cwd))
        if not target.is_dir() or not os.access(target,os.R_OK | os.X_OK):
            return self.owner.warn(f'Cannot open {target}')
        if remember and target != self.cwd:
            PressReveal(self.tree.viewport())
            self.previous.append(self.cwd)
        self.cwd = target
        self.path.setText(str(target))
        self.path.setCursorPosition(len(str(target)))
        self.tree.clearSelection()
        self.tree.setRootIndex(self.model.setRootPath(str(target)))
        self.stats()
        self.tree.setFocus()

    def back(self):
        if self.previous:
            self.go(self.previous.pop(),False)


class Files(Frame):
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
        self.panes = [Pane(self,source,'01'),Pane(self,destination,'02')]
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
        self.activate(self.panes[0])
        self.active.tree.setFocus()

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
        destinations = list(places(self.active))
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

    def disks(self):
        try:
            subprocess.Popen(['gnome-disks'])
        except OSError as exc:
            self.warn(str(exc))

    def menu(self, pos):
        selected = self.active.selected()
        target = selected[0] if selected else self.active.cwd
        heading = target.name or '/'
        symbol = 'folder' if target.is_dir() else 'file'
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
                    and not target.is_symlink() and target.is_file()
                    and not self.clip[0].is_symlink() and self.clip[0].is_file()
                    and target != self.clip[0])
            elif kind in ('open', 'edit', 'rename'):
                action.setEnabled(len(selected) == 1 and (kind != 'edit' or target.is_file()))
            elif kind not in ('plus','file'):
                action.setEnabled(bool(selected))
        menu.addSeparator()
        menu.addAction(icon('terminal'),'Shell here\tCtrl+Alt+T',self.shell)
        menu.addAction(icon('folder'),'Places',self.locations)
        menu.addAction(icon('reload'),'Refresh\tF5',self.refresh)
        menu.exec(pos)
        menu.deleteLater()

    def refresh(self):
        for pane in self.panes:
            while not pane.cwd.is_dir() and pane.cwd != pane.cwd.parent:
                pane.cwd = pane.cwd.parent
            pane.tree.setRootIndex(pane.model.setRootPath(str(pane.cwd)))
            pane.path.setText(str(pane.cwd))
            pane.stats()

    def one(self):
        paths = self.active.selected()
        if len(paths)==1:
            return paths[0]
        self.warn('Select one item.')

    def launch(self):
        path = self.one()
        if path:
            self.open(path)

    def open(self, path):
        if Path(path).is_dir():
            self.active.go(Path(path))
        else:
            self.editor(Path(path))

    def edit(self):
        path = self.one()
        if path:
            self.editor(path)

    def shell(self):
        from terminal import open_shell
        open_shell(self,self.active.cwd)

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

    def editor(self, path):
        if not path.is_file():
            return self.warn('Select a regular file.')
        try:
            subprocess.Popen([sys.executable,str(Path(__file__).with_name('terminal.py')),str(path)])
        except OSError as exc:
            self.warn(str(exc))

    def copy(self, move):
        paths = self.active.selected()
        if paths:
            self.clip, self.move_clip = paths, move
            self.status.setText(f'{"MOVE" if move else "COPY"}   /   {len(paths)} selected   ·   Choose a folder and paste')

    def paste(self):
        if self.clip:
            paths, dest, move = self.clip[:], self.active.cwd, self.move_clip
            self.start('Moving' if move else 'Copying', lambda:transfer(paths,dest,move))
        else:
            self.warn('Copy or cut items first.')

    def replace(self, target):
        if self.move_clip or len(self.clip) != 1:
            return self.warn('Copy one file before replacing another.')
        try:
            change = Replacement(self.clip[0], target)
        except (ValueError, OSError) as exc:
            return self.warn(str(exc))
        message = QLabel()
        message.setTextFormat(Qt.TextFormat.PlainText)
        message.setWordWrap(True)
        message.setText(f'Replace\n{target}\n\nWith the copied file\n{change.source}\n\n'
                        f'Keep a verified backup of the original at\n{change.backup}')
        if self.prompt('Replace file', message, 'Replace', 'reload'):
            self.start('Replacing', change.apply)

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

    def new(self, folder):
        path = self.name('New folder' if folder else 'New file')
        if path:
            self.start('Creating',path.mkdir if folder else lambda:path.touch(exist_ok=False))

    def rename(self):
        src = self.one()
        if src:
            dst = self.name('Rename',src.name)
            if dst:
                if os.path.lexists(dst):
                    return self.warn('That name is already in use.')
                self.start('Renaming',lambda:run(['mv','--update=none-fail','-T','--',str(src),str(dst)]))

    def delete(self):
        paths = self.active.selected()
        if not paths:
            return
        if any(p.is_mount() and not p.is_symlink() for p in paths):
            return self.warn('Cannot delete a mounted volume.')
        message = QLabel()
        message.setTextFormat(Qt.TextFormat.PlainText)
        message.setWordWrap(True)
        message.setText(f'Permanently delete {len(paths)} item(s), including folder contents?\n\n' +
                        '\n'.join(str(p) for p in paths[:5]))
        if self.prompt('Permanent deletion', message, 'Delete', 'delete'):
            self.start('Deleting',lambda:run(['rm','-r','--one-file-system','--',*map(str,paths)]))

    def start(self, title, work):
        if self.job:
            return
        self.status.setText(title+'…')
        self.setEnabled(False)
        self.job = Job(work)
        def done():
            error = self.job.error
            self.job.deleteLater()
            self.job = None
            self.setEnabled(True)
            if title=='Moving':
                self.clip = [p for p in self.clip if os.path.lexists(p)]
            self.refresh()
            self.active.tree.setFocus()
            self.status.setText('' if error else title+' complete')
            if error:
                self.warn(error)
        self.job.finished.connect(done)
        self.job.start()

    def closeEvent(self, event):
        if self.job:
            event.ignore()
        else:
            event.accept()


if __name__ == '__main__':
    app = QApplication(['aridfiles'])
    app.setStyle('Fusion')
    fields.install(app)
    for f in art.glob('*.ttf'):
        QFontDatabase.addApplicationFont(str(f))
    app.setFont(font(14))
    app.setStyleSheet("""
        QWidget {color:#f4f1d9}
        QDialog,QMenu,QMessageBox {background:#031c10}
        QTreeView,QLineEdit,QMenu,QPushButton {background:#062416;border:1px solid #216c41;padding:6px}
        QTreeView::item {height:34px;border-bottom:1px solid #0d3421;padding-left:4px}
        QTreeView::item:selected {background:#155835;color:#f4f1d9;border-bottom:1px solid #86ee76}
        QTreeView::item:hover,QMenu::item:selected,QPushButton:hover {background:#155835}
        QHeaderView::section {background:#092c1a;color:#abcbab;border:none;padding:6px}
        QMenu::item {padding:8px 20px 8px 30px}
        QMenu::separator {background:#216c41;height:1px;margin:4px}
        QMenu::item:disabled {color:#628b70}
        QScrollBar {background:#031c10;width:10px;height:10px}
        QScrollBar::handle {background:#216c41}
    """)
    window = Files(Path(sys.argv[1]) if len(sys.argv)>1 else Path.home(),
                   Path(sys.argv[2]) if len(sys.argv)>2 else Path('/run/media/live') if Path('/run/media/live').is_dir() else Path.home())
    if app.platformName().startswith('wayland'):window.show()
    else:window.showMaximized()
    sys.exit(app.exec())
