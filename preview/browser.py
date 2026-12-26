"""The regular file-manager UI with an in-memory model and no filesystem API."""
from PyQt6.QtCore import Qt, QEvent
from PyQt6.QtGui import QStandardItemModel, QStandardItem, QKeySequence, QShortcut
from PyQt6.QtWidgets import (QHBoxLayout,QVBoxLayout,QWidget,QLabel,QLineEdit,
                              QPlainTextEdit,QHeaderView)
from instruments import Key,Meter,PressReveal,font,cream,leaf
from fileview import FILE_STYLE,FileView,Tree,icon
from platters import Platter
from pressdialog import PressDialog
from workspace import label
from session import Path,ROOT,VOLUMES
import fields


def edit(parent,session,path):
    if session.nodes.get(path) is None:return
    box=PressDialog(parent)
    box.setWindowTitle(path.name)
    box.resize(min(820,parent.width()),min(550,parent.height()))
    stack=QVBoxLayout(box)
    stack.setContentsMargins(25,24,32,22)
    stack.addWidget(label('NVIM    /    '+path.name,18,leaf,True))
    text=QPlainTextEdit(session.nodes[path])
    text.setTabChangesFocus(True)
    stack.addWidget(text)
    line=label('INSERT    /    '+str(path),13,cream)
    stack.addWidget(line)
    def save():
        session.put(path,text.toPlainText())
        line.setText('WRITTEN    /    '+str(path))
    actions=QHBoxLayout()
    actions.addWidget(Key('SAVE    CTRL+S',save,'file'))
    actions.addWidget(Key('CLOSE    CTRL+Q',box.reject,'close'))
    stack.addLayout(actions)
    QShortcut(QKeySequence('Ctrl+S'),box,activated=save)
    QShortcut(QKeySequence('Ctrl+Q'),box,activated=box.reject)
    text.setFocus()
    box.exec()
    box.deleteLater()


class Pane(QWidget):
    def __init__(self,owner,initial,number):
        super().__init__()
        self.owner=owner
        self.session=owner.session
        self.previous=[]
        self.cwd=ROOT
        layout=QVBoxLayout(self)
        layout.setContentsMargins(0,0,0,0)
        self.strip=Platter(self,number)
        layout.addWidget(self.strip)
        nav=QHBoxLayout()
        for title,kind,action in [('Back','back',self.back),('Up','up',lambda:self.go(self.cwd.parent))]:
            button=Key('',action,kind,mini=True)
            button.setFixedWidth(41)
            button.setAccessibleName(title)
            button.setToolTip(title)
            nav.addWidget(button)
        self.path=QLineEdit()
        self.path.installEventFilter(self)
        self.path.returnPressed.connect(lambda:self.go(self.path.text()))
        nav.addWidget(self.path)
        layout.addLayout(nav)
        self.tree=Tree()
        self.tree.phase=float(number)*1.6
        fields.frame(self.tree)
        self.model=QStandardItemModel(self)
        self.tree.setModel(self.model)
        self.tree.setRootIsDecorated(False)
        self.tree.setSelectionMode(Tree.SelectionMode.ExtendedSelection)
        self.tree.setEditTriggers(Tree.EditTrigger.NoEditTriggers)
        self.tree.setSelectionBehavior(Tree.SelectionBehavior.SelectRows)
        self.tree.activated.connect(lambda idx:owner.open(self.item(idx)))
        self.tree.activatedPane.connect(lambda:owner.activate(self))
        self.tree.setContextMenuPolicy(Qt.ContextMenuPolicy.CustomContextMenu)
        self.tree.customContextMenuRequested.connect(self.context)
        layout.addWidget(self.tree,1)
        self.info=label('',12)
        self.capacity=Meter()
        bar=QHBoxLayout()
        bar.addWidget(self.info)
        bar.addWidget(self.capacity,1)
        layout.addLayout(bar)
        self.model.setHorizontalHeaderLabels(['Name','Size'])
        self.tree.header().setStretchLastSection(False)
        self.tree.header().setSectionResizeMode(0,QHeaderView.ResizeMode.Stretch)
        self.tree.setColumnWidth(1,88)
        self.tree.selectionModel().selectionChanged.connect(self.stats)
        self.go(initial,False)

    def eventFilter(self,obj,event):
        if event.type()==QEvent.Type.FocusIn:self.owner.activate(self)
        return False

    def context(self,pos):
        self.owner.activate(self)
        index=self.tree.indexAt(pos)
        if not index.isValid():self.tree.clearSelection()
        elif not self.tree.selectionModel().isSelected(index):self.tree.setCurrentIndex(index)
        self.owner.menu(self.tree.viewport().mapToGlobal(pos))

    def item(self,index):
        return self.cwd/self.model.item(index.row(),0).text()

    def selected(self):
        return [self.item(idx) for idx in self.tree.selectionModel().selectedRows()]

    def stats(self):
        kind,fs,total,free=VOLUMES[self.cwd.parts[1]] if self.cwd!=ROOT else ('disk','VOLUMES',1,1)
        self.volume=f'{fs}   /   {total:g} GiB' if self.cwd!=ROOT else 'ALL VOLUMES'
        self.capacity.set(1-free/total)
        self.strip.kind=kind
        self.strip.update()
        self.info.setText(f'{len(self.selected()):02} SELECTED    /    {free:g} GiB free' if self.cwd!=ROOT else 'SELECT VOLUME')

    def back(self):
        while self.previous:
            path=self.previous.pop()
            if self.owner.isFolder(path):return self.go(path,False)

    def go(self,path,remember=True):
        target=self.session.resolve(self.cwd,path)
        self.path.setText(str(self.cwd))
        if not self.owner.isFolder(target):return self.owner.warn('Folder not found.')
        if target!=self.cwd and remember:
            self.previous.append(self.cwd)
            PressReveal(self.tree.viewport())
        self.cwd=target
        self.path.setText(str(target))
        self.model.removeRows(0,self.model.rowCount())
        for p in self.session.children(target):
            content=self.session.nodes[p]
            kind='folder' if content is None else 'file'
            size='' if content is None else str(len(content.encode()))+' B'
            self.model.appendRow([QStandardItem(icon(kind),p.name),QStandardItem(size)])
        self.stats()
        self.tree.setFocus()


class Browser(FileView):
    paneType=Pane
    def __init__(self,console,start,readonly=False):
        self.console=console
        self.session=console.session
        self.locked=Path(start).parts[1] if readonly else None
        super().__init__(Path(start),Path('/Archive/Recovered'))
        self.setStyleSheet(FILE_STYLE)
        self.setWindowTitle('Aridlin Files')
        if readonly:self.status.setText('READ ONLY    /    '+self.locked)

    def isFolder(self,p):
        return p in self.session.nodes and self.session.nodes[p] is None

    def isFile(self,p):
        return self.session.nodes.get(p) is not None

    canReplace=isFile

    def places(self,pane):
        yield 'Volumes','disk',ROOT
        for name,(kind,*_) in VOLUMES.items():
            yield name,'win' if kind=='winusb' else kind,ROOT/name
        for name in ('Windows/System32','Users','ProgramData','Users/Morgan/AppData','Users/Morgan/Documents'):
            path=ROOT/'Windows'/name
            if self.isFolder(path):yield path.name,'win',path

    def disks(self):
        self.console.diskImages(self)

    def shell(self):
        self.console.terminal(self,self.active.cwd,self.locked)
        self.refresh()

    def writable(self,*paths):
        if any(p.parent==ROOT or p==ROOT or p.parts[1]==self.locked for p in paths):
            self.status.setText('READ ONLY    /    Choose another destination')
            return False
        return True

    def open(self,path):
        if self.isFolder(path):self.active.go(path)
        else:self.editor(path)

    def editor(self,path):
        if not self.isFile(path):return self.warn('Select a file.')
        if self.writable(path):
            edit(self,self.session,path)
            self.refresh()
        else:self.console.document(self,path.name,self.session.nodes[path])

    def refresh(self):
        active=self.active
        for pane in self.panes:
            path=pane.cwd
            while not self.isFolder(path):path=path.parent
            pane.go(path,False)
        active.tree.setFocus()

    def finish(self,action,work):
        try:work()
        except ValueError as exc:return self.warn(str(exc))
        self.refresh()
        self.console.journal.add({'MOVE':'Moving','COPY':'Copying','REPLACE':'Replacing','DELETE':'Deleting',
                                  'CREATE':'Creating','RENAME':'Renaming'}[action])
        self.status.setText(action+'    /    Complete')

    def paste(self):
        dest=self.active.cwd
        if not self.clip:return self.warn('Copy or cut items first.')
        if not self.writable(dest/'item') or self.move_clip and not self.writable(*self.clip):return
        pairs=[(p,dest/p.name) for p in self.clip]
        def apply():
            self.session.transfer(pairs,self.move_clip)
            if self.move_clip:self.clip=[]
        self.finish('MOVE' if self.move_clip else 'COPY',apply)

    def new(self,folder):
        path=self.name('New folder' if folder else 'New file')
        if not path or not self.writable(path):return
        if path in self.session.nodes:return self.warn('Name already in use.')
        self.finish('CREATE',lambda:self.session.put(path,None if folder else ''))

    def rename(self):
        src=self.one()
        if not src or not self.writable(src):return
        dst=self.name('Rename',src.name)
        if dst:self.finish('RENAME',lambda:self.session.transfer([(src,dst)],True))

    def delete(self):
        paths=self.active.selected()
        if not paths or not self.writable(*paths):return
        if self.prompt('Delete',label('Delete '+str(len(paths))+' selected items?'),'Delete','delete'):
            self.finish('DELETE',lambda:self.session.remove(paths))

    def replace(self,target):
        source=self.clip[0]
        backup=target.with_name(target.name+'.bak')
        if not self.writable(target) or not self.isFile(source):return
        if backup in self.session.nodes:return self.warn('Backup already exists.')
        if self.prompt('Replace file',label('Keep '+backup.name+' and replace the original?'),'Replace','reload'):
            self.session.put(backup,self.session.nodes[target])
            self.finish('REPLACE',lambda:self.session.put(target,self.session.nodes[source]))
