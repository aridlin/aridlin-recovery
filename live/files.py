"""Aridlin dual-pane file manager for the live desktop."""
import os
import subprocess
import sys
from pathlib import Path

from PyQt6.QtCore import Qt, QDir, QStorageInfo, QThread, QEvent
from PyQt6.QtGui import QFileSystemModel, QFontDatabase
from PyQt6.QtWidgets import (QApplication, QFileIconProvider, QHBoxLayout,
    QLabel, QLineEdit, QTreeView, QVBoxLayout, QWidget)
from fileview import FILE_STYLE, FileView, Tree, icon
from platters import Platter, volume_kind
import fields
from fileops import Replacement, transfer, run
from instruments import Meter, PressReveal, Key, art, font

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


class Pane(QWidget):
    treeType = Tree

    def make_model(self):
        model = QFileSystemModel(self)
        self.provider = Icons()
        model.setIconProvider(self.provider)
        model.setFilter(QDir.Filter.AllEntries | QDir.Filter.NoDotAndDotDot |
                        QDir.Filter.Hidden | QDir.Filter.System)
        return model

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
        self.tree = self.treeType()
        self.tree.phase = int(number)*1.6
        fields.frame(self.tree)
        self.model = self.make_model()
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
        self.tree.activated.connect(lambda idx:self.owner.open(self.model.filePath(idx)))
        self.tree.activatedPane.connect(lambda:self.owner.activate(self))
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
        # Counting selected ranges avoids building thousands of Path objects while dragging.
        count=sum(part.height() for part in self.tree.selectionModel().selection() if part.left()==0)
        self.info.setText(f'{count:02} SELECTED    /    {mode}    ')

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


class Files(FileView):
    paneType=Pane
    places=staticmethod(places)
    isFolder=staticmethod(Path.is_dir)
    isFile=staticmethod(Path.is_file)

    @staticmethod
    def canReplace(path):
        return not path.is_symlink() and path.is_file()

    def disks(self):
        try:
            subprocess.Popen(['gnome-disks'])
        except OSError as exc:
            self.warn(str(exc))

    def refresh(self):
        for pane in self.panes:
            while not pane.cwd.is_dir() and pane.cwd != pane.cwd.parent:
                pane.cwd = pane.cwd.parent
            pane.tree.setRootIndex(pane.model.setRootPath(str(pane.cwd)))
            pane.path.setText(str(pane.cwd))
            pane.stats()

    def open(self, path):
        if Path(path).is_dir():
            self.active.go(Path(path))
        else:
            self.editor(Path(path))

    def shell(self):
        from terminal import open_shell
        open_shell(self,self.active.cwd)

    def editor(self, path):
        if not path.is_file():
            return self.warn('Select a regular file.')
        try:
            subprocess.Popen([sys.executable,str(Path(__file__).with_name('terminal.py')),str(path)])
        except OSError as exc:
            self.warn(str(exc))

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
            from journal import Journal
            error = self.job.error
            Journal.live().add(title,'Failed' if error else 'Completed')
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

if __name__ == '__main__':
    app = QApplication(['aridfiles'])
    app.setStyle('Fusion')
    fields.install(app)
    for f in art.glob('*.ttf'):
        QFontDatabase.addApplicationFont(str(f))
    app.setFont(font(14))
    app.setStyleSheet(FILE_STYLE)
    window = Files(Path(sys.argv[1]) if len(sys.argv)>1 else Path.home(),
                   Path(sys.argv[2]) if len(sys.argv)>2 else Path('/run/media/live') if Path('/run/media/live').is_dir() else Path.home())
    if app.platformName().startswith('wayland'):window.show()
    else:window.showMaximized()
    sys.exit(app.exec())
