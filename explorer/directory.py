"""One flat folder per pane. The view requests data only for painted rows."""
import os
import stat
from pathlib import Path
from threading import Event
from typing import NamedTuple

from PyQt6.QtCore import (QAbstractTableModel, QDateTime, QDir, QFileSystemWatcher, QModelIndex,
                          QObject, QRunnable, QStandardPaths, QThreadPool, QTimer, Qt, pyqtSignal)
from fileview import icon
from navigation import artwork,symbol
from media import IMAGE, MOVIE, EXE, OFFICE, Thumbnails

PREVIEW_TYPES = IMAGE | MOVIE | EXE | OFFICE | {"pdf"}


class Entry(NamedTuple):
    name: str
    folder: bool
    size: int
    modified: int
    mode: int = 0
    repo: bool = False

    @property
    def suffix(self):
        return self.name.rpartition('.')[2].lower() if '.' in self.name else ''

    @property
    def kind(self):
        if stat.S_ISLNK(self.mode):
            return 'LINK'
        if self.folder:
            return 'GIT' if self.repo else 'FOLDER'
        return self.suffix.upper() or 'FILE'

    @property
    def access(self):
        if os.name=='nt':
            return 'Writable' if self.mode & stat.S_IWRITE else 'Read only'
        return stat.filemode(self.mode)[1:] if self.mode else '—'



def by_date(path):
    if path.name.casefold() in ('downloads','documents'):
        return True
    standard = QStandardPaths.StandardLocation
    return any(str(path) == QStandardPaths.writableLocation(k)
               for k in (standard.DownloadLocation, standard.DocumentsLocation))


def readable(size):
    for unit in ('B','KiB','MiB','GiB','TiB'):
        if size < 1024 or unit=='TiB':
            return f'{size} B' if unit=='B' else f'{size:.1f} {unit}'
        size /= 1024


class Results(QObject):
    ready = pyqtSignal(object, object, str)


class Scan(QRunnable):
    def __init__(self, sink, token, folder, hidden, column, descending, existing):
        super().__init__()
        self.sink, self.token = sink, token
        self.folder, self.hidden = folder, hidden
        self.column, self.descending, self.existing = column, descending, existing

    def run(self):
        if self.token.is_set():
            return
        try:
            if self.existing is None:
                rows = []
                with os.scandir(self.folder) as files:
                    for f in files:
                        if self.token.is_set():
                            return
                        if not self.hidden and f.name.startswith('.'):
                            continue
                        try:
                            info = f.stat(follow_symlinks=False)
                            if not self.hidden and getattr(info,'st_file_attributes',0) & 6:
                                continue
                            folder=f.is_dir()
                            repo=folder and not f.is_symlink() and os.path.exists(os.path.join(f.path,'.git'))
                            rows.append(Entry(f.name, folder, info.st_size, info.st_mtime_ns, info.st_mode,repo))
                        except FileNotFoundError:
                            continue
                        except OSError:
                            rows.append(Entry(f.name,False,0,0))
            else:
                rows = self.existing.copy()
            if self.token.is_set():
                return
            key = {0:lambda r:r.name.casefold(), 1:lambda r:r.size, 2:lambda r:r.kind, 3:lambda r:r.modified}
            rows.sort(key=key.get(self.column,key[0]),reverse=self.descending)
            if self.column != 3:
                rows.sort(key=lambda r:not r.folder)
            if not self.token.is_set():
                self.sink.ready.emit(self.token,rows,'')
        except OSError as error:
            self.sink.ready.emit(self.token,[],str(error))


class Directory(QAbstractTableModel):
    scans = QThreadPool()
    scans.setMaxThreadCount(3)
    updated = pyqtSignal()

    def __init__(self,pane):
        super().__init__(pane)
        self.pane = pane
        self.folder = None
        self.column, self.descending = 0, False
        self.hidden = False
        self.query = ''
        self.media = 0
        self.all = self.rows = []
        self.mixed = False
        self.candidates = []
        self.cursor = self.goal = 0
        self.sizes = {}
        self.waiting = set()
        self.want = None
        self.previous_name = None
        self.collect = QTimer(self)
        self.collect.setSingleShot(True)
        self.collect.timeout.connect(self.more)
        self.icons = icon('file'), icon('folder')
        self.images = Thumbnails.shared()
        self.images.ready.connect(self.icon_ready)
        self.token = None
        self.sink = Results()
        self.sink.ready.connect(self.apply)
        self.watcher = QFileSystemWatcher(self)
        self.timer = QTimer(self)
        self.timer.setSingleShot(True)
        self.timer.timeout.connect(self.reload)
        self.watcher.directoryChanged.connect(lambda _: self.timer.start(60))

    def icon_ready(self,key):
        if self.mixed and key in self.waiting and not self.collect.isActive():
            self.collect.start(16)
        if key[0].suffix.lower()=='.exe' and key[0].parent==self.folder:
            self.pane.tree.viewport().update()

    def setFilter(self, flags):
        self.hidden = bool(flags & QDir.Filter.Hidden)

    def setRootPath(self,path):
        folder = Path(path)
        if folder != self.folder:
            if self.watcher.directories():
                self.watcher.removePaths(self.watcher.directories())
            self.folder = folder
            self.sizes.clear()
            self.previous_name = None
            self.media = 0
            self.reset_rows([],False)
            self.column, self.descending = (3,True) if by_date(folder) else (0,False)
            header = self.pane.tree.header()
            header.blockSignals(True)
            header.setSortIndicator(self.column, Qt.SortOrder.DescendingOrder if self.descending
                                    else Qt.SortOrder.AscendingOrder)
            header.blockSignals(False)
        if not self.watcher.directories():
            self.watcher.addPath(str(folder))
        self.reload()
        return QModelIndex()

    def reload(self, existing=None):
        self.timer.stop()
        if self.token:
            self.token.set()
        self.token = Event()
        self.scans.start(Scan(self.sink,self.token,self.folder,self.hidden,
                              self.column,self.descending,existing))
        if not self.rows:
            self.pane.info.setText('READING…')

    def sort(self,column,order):
        self.column, self.descending = column, order == Qt.SortOrder.DescendingOrder
        if self.folder:
            self.reload(None if self.token else self.all)

    def apply(self,token,rows,error):
        if self.token is not token:
            return
        self.token = None
        if self.sizes:
            self.sizes={r:self.sizes[r] for r in rows if r in self.sizes}
        self.reset_rows(rows,True)
        if error:
            self.pane.owner.note(error)
        self.pane.stats()
        self.updated.emit()

    def set_mixed(self,show):
        view=self.pane.tree
        if show and view.currentIndex().isValid():
            self.previous_name=self.fileName(view.currentIndex())
        self.mixed=show
        self.media=0
        self.reset_rows(self.all,True)
        self.updated.emit()

    @property
    def has_more(self):
        return self.cursor<len(self.candidates)

    def more(self):
        # Resolve a short run in display order. Never enumerate codecs for a
        # whole drive on entry, or publish a row before a real bitmap exists.
        if not self.mixed or not self.has_more or len(self.rows)>=self.goal:
            return
        batch=[]
        self.waiting.clear()
        end=min(len(self.candidates),self.cursor+10)
        blocked=False
        for row in self.candidates[self.cursor:end]:
            if len(self.rows)+len(batch)>=self.goal:
                break
            if row not in self.sizes:
                key=(self.folder/row.name,row.modified,row.size,480)
                result=self.images.request(key)
                if result is None:
                    self.waiting.add(key)
                    blocked=True
                else:
                    img=result[0]
                    self.sizes[row]=img.size() if not img.isNull() else None
            if not blocked:
                self.cursor+=1
                if self.sizes[row]:
                    batch.append(row)
        if batch:
            first=len(self.rows)
            self.beginInsertRows(QModelIndex(),first,first+len(batch)-1)
            self.rows.extend(batch)
            self.endInsertRows()
            if self.want is not None:
                for i,row in enumerate(batch,first):
                    if row.name==self.want:
                        self.pane.tree.setCurrentIndex(self.index(i,0))
                        self.want=None
                        break
            if first==0 and self.want is None and not self.pane.tree.pending_all and not self.pane.tree.currentIndex().isValid():
                self.pane.tree.setCurrentIndex(self.index(0,0))
        if self.has_more and len(self.rows)<self.goal:
            self.collect.start(120 if self.waiting else 1)
        if batch or not self.has_more:
            self.updated.emit()

    def extend(self):
        if self.mixed and self.has_more and self.goal<=len(self.rows)+5:
            self.goal+=18
            self.collect.start(1)

    def reset_rows(self,rows,preserve):
        view = self.pane.tree
        keep = set()
        current = None
        if preserve and view.model() is self:
            keep = {self.fileName(i) for i in view.selectionModel().selectedRows()}
            if view.currentIndex().isValid():
                current = self.fileName(view.currentIndex())
        if self.mixed and preserve and self.rows:
            self.previous_name=current
        if not self.mixed and preserve and self.previous_name:
            if current is None:
                current=self.previous_name
                keep.add(current)
            self.previous_name=None
        self.collect.stop()
        self.waiting.clear()
        self.candidates=[]
        self.cursor=0
        scroll = view.verticalScrollBar().value()
        self.beginResetModel()
        self.all = rows
        self.rows = [r for r in rows if self.query in r.name.casefold()] if self.query else rows
        if self.mixed:
            extensions=(PREVIEW_TYPES,MOVIE,IMAGE)[self.media]
            self.candidates=[r for r in self.rows if not r.folder and r.suffix in extensions]
            self.rows=[]
            self.goal=18
            self.want=current if current and any(r.name==current for r in self.candidates[:18]) else None
            self.collect.start(0)
        self.endResetModel()
        if not self.mixed and (keep or current):
            from PyQt6.QtCore import QItemSelection, QItemSelectionModel
            flags = QItemSelectionModel.SelectionFlag
            selection = QItemSelection()
            for n,row in enumerate(self.rows):
                if row.name == current:
                    view.selectionModel().setCurrentIndex(self.index(n,0),flags.NoUpdate)
                if row.name in keep:
                    selection.select(self.index(n,0),self.index(n,3))
            view.selectionModel().select(selection,flags.ClearAndSelect)
        if preserve and not self.mixed:
            view.verticalScrollBar().setValue(scroll)
            if view.currentIndex().isValid():
                view.scrollTo(view.currentIndex())

    def cycle_media(self):
        self.media=(self.media+1)%3
        self.reset_rows(self.all,False)
        self.updated.emit()

    def filter(self,text):
        if self.query != text.casefold():
            self.query = text.casefold()
            self.reset_rows(self.all,False)
            self.updated.emit()

    def rowCount(self,parent=QModelIndex()):
        return 0 if parent.isValid() else len(self.rows)

    def columnCount(self,parent=QModelIndex()):
        return 4

    def headerData(self,section,orientation,role):
        if orientation==Qt.Orientation.Horizontal and role==Qt.ItemDataRole.DisplayRole:
            return ('Name','Size','Type','Modified')[section]

    def index(self,row,column=0,parent=QModelIndex()):
        if isinstance(row,str):
            name = Path(row).name
            row = next((i for i,r in enumerate(self.rows) if r.name==name),-1)
        return super().index(row,column,parent)

    def fileName(self,index):
        return self.rows[index.row()].name if index.isValid() else ''

    def filePath(self,index):
        return str(self.folder / self.fileName(index))

    def flags(self,index):
        return super().flags(index) | Qt.ItemFlag.ItemIsDragEnabled

    def data(self,index,role):
        if not index.isValid() or index.row()>=len(self.rows):
            return
        row = self.rows[index.row()]
        col = index.column()
        if role==Qt.ItemDataRole.DecorationRole and col==0:
            if not row.folder and row.name.lower().endswith('.exe'):
                result=self.images.request((self.folder/row.name,row.modified,row.size,480))
                if result and not result[0].isNull():
                    ratio = self.pane.tree.devicePixelRatioF()
                    side = round(20*ratio)
                    image = result[0].scaled(side,side,Qt.AspectRatioMode.KeepAspectRatio,
                                             Qt.TransformationMode.SmoothTransformation)
                    image.setDevicePixelRatio(ratio)
                    return image
            if row.folder:return artwork(symbol(self.folder/row.name,row.repo))
            return self.icons[False]
        if role==Qt.ItemDataRole.TextAlignmentRole and col==1:
            return Qt.AlignmentFlag.AlignRight|Qt.AlignmentFlag.AlignVCenter
        if role==Qt.ItemDataRole.ToolTipRole:
            return f'{row.name}\n{row.kind}  ·  {row.size:,} bytes  ·  {row.access}'
        if role==Qt.ItemDataRole.DisplayRole:
            if col==0:
                return row.name
            if col==1:
                return '' if row.folder else readable(row.size)
            if col==2:
                return row.kind
            if col==3:
                return QDateTime.fromMSecsSinceEpoch(row.modified//1000000).toString('yyyy-MM-dd HH:mm')
