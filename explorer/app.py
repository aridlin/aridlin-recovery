"""Standalone Aridlin Files. Run directly or from either portable distribution."""
import os
from pathlib import Path
import shutil
import secrets
import subprocess
import sys

HERE = Path(__file__).resolve().parent
sys.path[:0] = [str(HERE), str(HERE.parent/'live'), str(HERE.parent/'dither-press')]

import updates
if __name__ == '__main__':
    updates.redirect()

from PyQt6 import sip
from PyQt6.QtCore import (QDir, QEvent, QFile, QItemSelection, QItemSelectionModel, QSettings, QStandardPaths,
                          QThread, QUrl, Qt, pyqtSignal)
from PyQt6.QtGui import QDesktopServices, QKeySequence, QShortcut
from PyQt6.QtWidgets import QApplication, QBoxLayout, QHBoxLayout, QSplitter, QSizePolicy, QStackedWidget, QWidget, QVBoxLayout

import fields
import operations
from navigation import Tabs,History,address,artwork,symbol
from folderart import platter
from laptop import DockKey, compact_strip
from repository import Repository
from places import Places
from commands import Commands
from directory import Directory
from preview import Rail, QuickLook, Properties
from components import Confirm, PressPanel, PressWindow, application, label
from files import Pane
from fileview import FILE_STYLE, FileView, icon
from instruments import Key, cream, leaf
from pressmenu import PressMenu
from shelf import ExplorerTree, Shelf, local_files, payload

WINDOWS = sys.platform == 'win32'
COPY_TOKEN = 'application/x-aridlin-cut'
LAYOUTS = ('Auto', 'Big screen', 'Laptop')


def short(parent, sequence, callback, local=False):
    binding = QShortcut(QKeySequence(sequence), parent, activated=callback)
    if local:
        binding.setContext(Qt.ShortcutContext.WidgetShortcut)


def button(name, symbol, fn, shortcut='', primary=False, control=Key):
    key = control(name.upper(), fn, symbol, mini=True, primary=primary)
    key.setAccessibleName(name)
    key.setToolTip(name + ('   '+shortcut if shortcut else ''))
    key.setSizePolicy(QSizePolicy.Policy.Ignored, QSizePolicy.Policy.Fixed)
    key.setMinimumWidth(36)
    return key


def locations():
    yield 'Home', 'folder', Path.home()
    for title in ('Downloads', 'Desktop', 'Documents', 'Pictures', 'Music', 'Videos'):
        location = getattr(QStandardPaths.StandardLocation, {'Downloads':'Download','Videos':'Movies'}.get(title,title)+'Location')
        path = QStandardPaths.writableLocation(location)
        if path and Path(path).is_dir():
            yield title, 'folder', Path(path)
    if WINDOWS:
        yield 'AppData', 'user', Path.home()/'AppData'
        yield 'System32', 'win', Path(os.getenv('SystemRoot', r'C:\Windows'))/'System32'
    else:
        yield 'Root', 'disk', Path('/')


class Browser(Pane):
    treeType = ExplorerTree
    compact = False

    def make_model(self):
        self.tree.setUniformRowHeights(True)
        model = Directory(self)
        if self.owner.settings.value('hidden',False,type=bool):
            model.setFilter(QDir.Filter.Hidden)
        return model

    def __init__(self, owner, initial, number):
        super().__init__(owner, initial, number)
        self.tree.pane = self
        self.tree.installEventFilter(self)
        self.model.modelAboutToBeReset.connect(self.tree.reset_selection)
        self.path.setFocusPolicy(Qt.FocusPolicy.TabFocus)
        self.tree.setDragEnabled(True)
        self.tree.setAcceptDrops(True)
        self.tree.setDragDropMode(self.tree.DragDropMode.DragDrop)
        self.tree.setDragDropOverwriteMode(False)
        self.tree.setDefaultDropAction(Qt.DropAction.CopyAction)
        self.path.setAccessibleName('Folder path')
        self.path.setFont(QApplication.font())
        self.search = fields.PressLine()
        self.search.setAccessibleName('Filter this folder')
        self.search.setPlaceholderText('Filter files in this folder')
        self.search.textChanged.connect(self.filter)
        self.search.returnPressed.connect(self.focus_results)
        self.layout().insertWidget(2, self.search)
        self.search.hide()
        self.rail = Rail(self)
        self.layout().removeWidget(self.tree)
        row = QHBoxLayout()
        row.setSpacing(0)
        row.addWidget(self.tree,10)
        row.addWidget(self.rail,12)
        self.layout().insertLayout(3,row,1)
        self.strip.installEventFilter(self)
        self.strip.setAcceptDrops(True)
        self.strip.setMouseTracking(True)
        self.strip.setToolTip('Folder history    Alt+Down    /    Middle-click for Mixed    Ctrl+M')
        self.history=History(self)
        self.tabs=Tabs(self)
        self.tabrow=tabrow=QHBoxLayout()
        tabrow.addWidget(self.tabs,1)
        self.git=button('Git','git',lambda:self.git_open(),'Ctrl+G')
        self.git.setSizePolicy(QSizePolicy.Policy.Fixed,QSizePolicy.Policy.Fixed)
        self.git.setFixedWidth(84)
        self.git.hide()
        tabrow.addWidget(self.git)
        plus=button('','plus',lambda:self.tabs.open())
        plus.setAccessibleName('New tab')
        plus.setToolTip('New tab    Ctrl+T')
        plus.setSizePolicy(QSizePolicy.Policy.Fixed,QSizePolicy.Policy.Fixed)
        plus.setFixedWidth(38)
        tabrow.addWidget(plus)
        self.layout().insertLayout(1,tabrow)
        self.repository()
        self.model.watcher.directoryChanged.connect(self.repository)
        for key, command in owner.actions:
            if key:
                short(self.tree, key, lambda c=command: self.owner.invoke(c), True)
        for key in ('Shift+F10', 'Menu'):
            short(self.tree, key, lambda: self.owner.contextMenu(), True)
        short(self.tree, 'Backspace', lambda: self.go(self.cwd.parent), True)
        for key, fn in [
            ('H', lambda:self.go(self.cwd.parent)), ('L', self.open_current),
            ('J',lambda:self.step(1)), ('K',lambda:self.step(-1)),
            ('Shift+J',lambda:self.step(1,True)), ('Shift+K',lambda:self.step(-1,True)),
            ('/',lambda:self.owner.find()), ('Space',lambda:self.owner.preview()),
            ('F7',lambda:self.owner.invoke('Folder')),
            ('Ctrl+Left',lambda:self.owner.focus_number(0)),
            ('Ctrl+Right',lambda:self.owner.focus_number(1)),
            ('Ctrl+Alt+C',lambda:self.owner.direct(False)),
            ('Ctrl+Alt+M',lambda:self.owner.direct(True))]:
            short(self.tree,key,fn,True)
        self.update_filter()

    def git_open(self):
        self.owner.activate(self)
        self.owner.git_view()

    def repository(self):
        self.repo=next((x for x in (self.cwd,*self.cwd.parents) if (x/'.git').exists()),None)
        self.git.setVisible(self.repo is not None)
        self.git.setToolTip('Inspect repository    Ctrl+G')
        if self.repo:
            head=self.repo/'.git'/'HEAD'
            if head.is_file() and not head.is_symlink():
                try:
                    with head.open(encoding='utf-8',errors='replace') as f:
                        branch=f.read(256).strip().removeprefix('ref: refs/heads/')
                    self.git.setToolTip(branch+'    /    Ctrl+G')
                except OSError:pass
        self.tabs.setTabIcon(self.tabs.currentIndex(),artwork(symbol(self.cwd,self.repo==self.cwd)))
        self.changes={}
        self.path.update()
        self.strip.update()

    def draw_folder(self,p,active,angle):
        mark=symbol(self.cwd,getattr(self,'repo',None)==self.cwd)
        if mark=='folder':return False
        platter(p,active,angle,mark,self.strip.height())
        return True

    def eventFilter(self,obj,event):
        if obj is getattr(self,'tree',None) and event.type()==QEvent.Type.Resize and hasattr(self,'rail'):
            self.columns()
        if obj is getattr(self,'strip',None) and self.compact and event.type()==QEvent.Type.Paint:
            compact_strip(self)
            return True
        if obj is getattr(self,'path',None) and address(self,obj,event):return True
        if obj is getattr(self,'strip',None) and event.type() in (QEvent.Type.DragEnter,QEvent.Type.DragMove,QEvent.Type.Drop):
            from navigation import destination
            folder=destination(event.mimeData())
            if folder:
                event.setDropAction(Qt.DropAction.CopyAction);event.accept()
                if event.type()==QEvent.Type.Drop:self.go(folder)
                return True
        if obj is getattr(self,'strip',None) and event.type() in (QEvent.Type.MouseButtonPress,QEvent.Type.MouseMove):
            disk = (self.compact and event.position().x()>=38) or (obj.width()>=315 and event.position().x() >= obj.width()-115)
            obj.setCursor(Qt.CursorShape.PointingHandCursor if disk else Qt.CursorShape.ArrowCursor)
            if disk and event.type()==QEvent.Type.MouseButtonPress and event.button() in (Qt.MouseButton.LeftButton,Qt.MouseButton.MiddleButton):
                if self.history.isVisible():
                    self.history.hide()
                    if event.button()==Qt.MouseButton.LeftButton:return True
                self.tree.setFocus()
                self.owner.activate(self)
                if event.button()==Qt.MouseButton.LeftButton:self.history.toggle()
                else:self.owner.toggle_mixed()
                return True
        return super().eventFilter(obj,event)

    def open_current(self):
        if self.tree.currentIndex().isValid():
            self.owner.open(self.model.filePath(self.tree.currentIndex()))

    def focus_results(self):
        self.tree.setFocus()
        self.select_result()

    def select_result(self):
        if self.tree.hasFocus():
            self.tree.setCurrentIndex(self.model.index(0,0,self.tree.rootIndex()))

    def step(self, delta, extend=False):
        self.tree.step(delta,Qt.KeyboardModifier.ShiftModifier if extend else Qt.KeyboardModifier.NoModifier)

    def update_filter(self):
        flags = QDir.Filter.AllEntries | QDir.Filter.NoDotAndDotDot
        if self.owner.settings.value('hidden', False, type=bool):
            flags |= QDir.Filter.Hidden | QDir.Filter.System
        self.model.setFilter(flags)

    def filter(self, text):
        self.tree.clearSelection()
        self.model.filter(text)

    def dismiss(self):
        self.search.clear()
        self.search.hide()
        self.tree.setFocus()

    def reset_path(self):
        self.path.setText(str(self.cwd))
        self.tree.setFocus()

    def go(self, path, remember=True):
        if hasattr(self, 'search'):
            self.dismiss()
        old=self.cwd
        super().go(path, remember)
        if hasattr(self,'tabs'):
            self.history.hide()
            self.tabs.visited(old)
            self.repository()
        self.tree.setCurrentIndex(self.model.index(-1, 0))

    def resizeEvent(self, event):
        super().resizeEvent(event)
        self.columns()
        if hasattr(self,'rail') and not self.rail.isHidden() and (event.oldSize().width()<900)!=(self.width()<900):
            self.tree.doItemsLayout()

    def set_compact(self,enabled):
        if self.compact==enabled:return
        self.compact=enabled
        self.layout().setSpacing(4 if enabled else 6)
        self.tabrow.setSpacing(4 if enabled else 6)
        if enabled:
            self.layout().removeWidget(self.strip)
            self.tabrow.insertWidget(0,self.strip)
            self.strip.setFixedSize(98,38)
            self.git.setFixedWidth(38)
            self.git.setText('')
        else:
            self.tabrow.removeWidget(self.strip)
            self.layout().insertWidget(0,self.strip)
            self.strip.setMinimumWidth(0)
            self.strip.setMaximumWidth(16777215)
            self.strip.setFixedHeight(68)
            self.git.setFixedWidth(84)
            self.git.setText('GIT')
        self.tree.header().setStyleSheet('QHeaderView::section{padding:3px 6px}' if enabled else '')
        self.tree.doItemsLayout()
        self.columns()

    def columns(self):
        if not hasattr(self,'capacity'):return
        mixed=hasattr(self,'rail') and not self.rail.isHidden()
        width=self.tree.width() if mixed else self.width()
        for col,threshold,extent in ((1,350,94 if self.compact else 111),(2,760,86),
                                     (3,555 if self.compact else 580,148 if self.compact else 136)):
            self.tree.setColumnHidden(col,width<threshold)
            self.tree.setColumnWidth(col,extent)
        self.capacity.setVisible(self.width()>=360)
        self.info.setVisible(self.width()>=285 and (self.compact or self.height()>=296))
        self.strip.setVisible(self.compact or self.height()>=280)



class Worker(QThread):
    progress = pyqtSignal(str)

    def __init__(self, work):
        super().__init__()
        self.work = work
        self.error = ''
        self.message = ''

    def run(self):
        try:
            self.message = self.work(self.progress.emit)
        except Exception as exc:
            self.error = str(exc)


class Explorer(PressWindow):
    updateMessage = pyqtSignal(str)
    windows = set()
    cut = None
    basket = {}
    actions = [('Ctrl+C', 'Copy'), ('Ctrl+X', 'Cut'), ('Ctrl+V', 'Paste'),
               ('F2', 'Rename'), ('Ctrl+Shift+N', 'Folder'), ('Ctrl+N', 'File'),
               ('Delete', 'Trash'), ('F4', 'Nvim'), ('Ctrl+Shift+D', 'Float'),
               ('Ctrl+Shift+C', 'Copy path'), ('Ctrl+Alt+H', 'SHA-256')]
    glyphs = dict(Open='open', Copy='copy', Cut='cut', Paste='paste', Rename='rename',
                  Folder='plus', File='file', Trash='delete', Nvim='edit', Float='open',
                  **{'Copy path':'copy', 'SHA-256':'verify'})
    activate = FileView.activate
    address = FileView.address
    contextMenu = FileView.contextMenu

    def prompt(self, title, content, action, kind):
        accepted = FileView.prompt(self,title,content,action,kind)
        self.activateWindow()
        return accepted

    def __init__(self, paths, existing=None):
        super().__init__('ARIDLIN FILES')
        self.settings = QSettings('Aridlin', 'Files')
        self.updateMessage.connect(self.note)
        self.mode = self.settings.value('layout', 'Auto')
        self.panes = []
        self.mixed = False
        self.focused = self.laptop = False
        self.active = self.job = self.shelf = self.partner = None
        self.setMinimumSize(568, 432)
        self.editor = None
        self.stack = QStackedWidget()
        self.body.addWidget(self.stack)
        self.browser = QWidget()
        self.stack.addWidget(self.browser)
        browser = QVBoxLayout(self.browser)
        browser.setContentsMargins(0,0,0,0)
        browser.setSpacing(10)
        self.status.setSizePolicy(QSizePolicy.Policy.Ignored, QSizePolicy.Policy.Fixed)
        self.footer.setStretch(0, 1)
        self.footer.setStretch(1, 0)
        self.cancel = Key('STOP', self.stop, 'close', mini=True)
        self.cancel.setFixedWidth(100)
        self.cancel.hide()
        self.footer.addWidget(self.cancel)
        self.basket_button = Key('BASKET', self.float_basket, 'copy', mini=True)
        self.basket_button.setFixedWidth(148)
        self.footer.addWidget(self.basket_button)
        self.show_basket_count()
        self.caption = label('LOCAL', 12, leaf)
        self.footer.addWidget(self.caption)
        self.tools = []
        self.toolbar = toolbar = QHBoxLayout()
        toolbar.setSpacing(6)
        for name, kind, fn, sequence in [
            ('Places','folder',self.places_menu,'Ctrl+P'),
            ('Pin','pin',self.pin,'Ctrl+D'),
            ('Filter','search',self.find,'Ctrl+F'),
            ('Terminal' if WINDOWS else 'Ghostty','terminal',self.terminal,'Ctrl+Alt+T'),
            ('Float','open',self.float_selection,''),
            ('Split','both',self.detach,'Ctrl+Shift+S'),
            ('Layout','settings',self.layout_menu,'Ctrl+Shift+L'),
            ('Keys','keys',self.commands,'Ctrl+K')]:
            key = button(name, kind, fn, sequence, name=='Float', DockKey)
            if name == 'Split':
                self.split_button = key
            self.tools.append(key)
            toolbar.addWidget(key)
            if sequence:
                short(self, sequence, fn)
        self.focus_key=button('Focus','win',self.toggle_focus,control=DockKey)
        self.tools.append(self.focus_key)
        toolbar.insertWidget(0,self.focus_key)
        short(self,'Ctrl+\\',self.toggle_focus)
        browser.addLayout(toolbar)
        center = QHBoxLayout()
        center.setSpacing(14)
        self.sidebar = PressPanel('PLACES')
        self.sidebar.setFixedWidth(211)
        center.addWidget(self.sidebar)
        self.split = QSplitter()
        self.split.setChildrenCollapsible(False)
        self.split.setHandleWidth(12)
        center.addWidget(self.split, 1)
        browser.addLayout(center, 1)
        self.bottom = []
        self.actions_bar = row = QHBoxLayout()
        row.setSpacing(5)
        for sequence, name in [('Return','Open')] + self.actions[:8]:
            key = button(name, self.glyphs[name], lambda n=name:self.invoke(n), sequence,control=DockKey)
            self.bottom.append(key)
            row.addWidget(key)
        browser.addLayout(row)
        if existing is not None:
            self.add(existing)
        for i, path in enumerate(paths):
            self.add(Browser(self, path, f'{i+1:02}'))
        self.activate(self.panes[0])
        self.active.tree.setFocus()
        self.status.setText('Ctrl+K   COMMANDS      F6   SWITCH PANE')
        self.places=Places(self,button,locations)
        for key, fn in [
            ('F1',self.commands), ('Ctrl+Shift+P',self.commands),
            ('Ctrl+1',lambda:self.focus_number(0)),('Ctrl+2',lambda:self.focus_number(1)),
            ('Ctrl+Tab',lambda:self.active.tabs.step(1)), ('Ctrl+Shift+Tab',lambda:self.active.tabs.step(-1)), ('Alt+Home',lambda:self.active.go(Path.home())),
            ('Ctrl+M',self.toggle_mixed), ('Ctrl+Shift+I',self.cycle_media),
            ('F6',self.switch), ('Ctrl+L',self.address), ('F5',self.refresh),
            ('Alt+Up',lambda:self.active.go(self.active.cwd.parent)),
            ('Alt+Left',lambda:self.active.back()), ('Ctrl+H',self.toggle_hidden),
            ('Ctrl+T',lambda:self.active.tabs.open()), ('Ctrl+Shift+T',lambda:self.active.tabs.reopen()),
            ('Ctrl+Alt+N',self.new_window),
            ('Alt+Down',lambda:self.active.history.toggle()), ('Ctrl+G',self.git_view),('Alt+Return',self.properties), ('F9',self.terminal),
            ('Ctrl+B',self.toggle_basket), ('Ctrl+Shift+B',self.float_basket),
            ('Ctrl+Alt+B',self.clear_basket),
            ('Esc',self.stop),
            ('Ctrl+Shift+M',self.missing), ('Ctrl+Shift+V',self.compare)]:
            short(self, key, fn)
        QShortcut(QKeySequence('Ctrl+W'),self,activated=self.close_tab).setAutoRepeat(False)
        area=self.screen().availableGeometry()
        self.resize(min(1320 if len(self.panes)>1 else 760,area.width()),min(820,area.height()))
        self.adapt()
        self.setAttribute(Qt.WidgetAttribute.WA_DeleteOnClose)
        Explorer.windows.add(self)

    def add(self, pane):
        pane.owner = self
        self.panes.append(pane)
        self.split.addWidget(pane)
        pane.show()
        pane.strip.number = f'{len(self.panes):02}'

    def resizeEvent(self, event):
        super().resizeEvent(event)
        if hasattr(self, 'bottom'):
            self.adapt()

    def adapt(self):
        width,height = self.width(),self.height()
        spacious = self.mode=='Big screen' or (self.mode=='Auto' and width>=1220 and height>=790)
        spacious = spacious and width >= (1040 if len(self.panes)>1 else 830) and height>=600
        self.compactFrame = self.laptop = not spacious
        self.sidebar.setVisible(spacious)
        self.hud.setText(('BIG SCREEN' if spacious else 'LAPTOP') if width>=690 else '')
        self._align()
        if self.laptop:
            # Leave the window controls in their title bar hit region.
            inset = self.shell.contentsMargins().left()
            self.shell.setContentsMargins(22,8,22,10)
            self.head.setContentsMargins(63,0,inset-22,0)
        # The two PressWindow spacers clear the frame rules above and below the body.
        self.shell.itemAt(1).spacerItem().changeSize(0,15 if self.laptop else 40)
        self.shell.itemAt(3).spacerItem().changeSize(0,17 if self.laptop else 42)
        self.shell.invalidate()
        direction=QBoxLayout.Direction
        self.browser.layout().setDirection(direction.LeftToRight if self.laptop else direction.TopToBottom)
        self.browser.layout().setSpacing(7 if self.laptop else 10)
        pair=len(self.panes)==2
        focused=self.laptop and pair and (self.focused or width<890)
        self.caption.setText('MIXED' if self.mixed else
                             'PANE '+self.active.strip.number if focused else
                             'DUAL PANE' if pair else 'SINGLE PANE')
        self.focus_key.setVisible(self.laptop and pair)
        self.focus_key.setEnabled(not self.job)
        self.focus_key.setText('SWITCH' if width<890 else 'BOTH' if focused or self.mixed else 'FOCUS')
        self.focus_key.setToolTip('Switch pane    F6' if width<890 else 'Focus one pane or show both    Ctrl+\\')
        self.focus_key.setAccessibleName(self.focus_key.text().title())
        self.focus_key.iconName='both' if self.focus_key.text()=='BOTH' else 'focus'
        self.split_button.setAccessibleName('Join' if self.partner else 'Split' if pair else 'Dual')
        self.split_button.setToolTip(self.split_button.accessibleName()+'   Ctrl+Shift+S')
        for layout,keys in ((self.toolbar,self.tools),(self.actions_bar,self.bottom)):
            layout.setDirection(direction.TopToBottom if self.laptop else direction.LeftToRight)
            layout.setSpacing(4 if self.laptop else 6)
            for key in keys:
                key.setText(key.accessibleName().upper())
                key.dock(self.laptop,68 if width>=980 and height>=570 else 42)
        self.split.setHandleWidth(7 if self.laptop else 12)
        for pane in self.panes:
            pane.set_compact(self.laptop)
            pane.setVisible(pane is self.active or not (focused or self.mixed))

    def toggle_focus(self):
        if self.job or not self.laptop or len(self.panes)!=2:return
        if self.width()<890:
            return self.switch()
        if self.mixed:
            self.toggle_mixed()
            self.focused=False
        else:
            self.focused=not self.focused
        self.adapt()
        self.active.tree.setFocus()

    def focus_number(self, index):
        if self.job:return
        if len(self.panes)==2:
            target=self.panes[index]
            if self.mixed and target is not self.active:
                self.toggle_mixed()
            if target.isHidden():
                self.activate(target)
                self.adapt()
            target.tree.setFocus()
        elif self.partner and self.active.strip.number!=f'{index+1:02}':
            self.switch()
        else:
            self.active.tree.setFocus()

    def commands(self):
        if self.job:
            return
        items = [
            ('Focus address','folder','Ctrl+L',self.address),
            ('Filter this folder','settings','Ctrl+F  /',self.find),
            ('Next pane or window','copy','F6',self.switch),
            ('Focus first pane','folder','Ctrl+1',lambda:self.focus_number(0)),
            ('Focus second pane','folder','Ctrl+2',lambda:self.focus_number(1)),
            ('Copy to other pane','copy','Ctrl+Alt+C',lambda:self.direct(False)),
            ('Move to other pane','cut','Ctrl+Alt+M',lambda:self.direct(True)),
            ('Compare file contents','verify','Ctrl+Shift+V',self.compare),
            ('Select missing names','verify','Ctrl+Shift+M',self.missing),
            ('Float selection','open','Ctrl+Shift+D',self.float_selection),
            ('Add or remove from basket','plus','Ctrl+B',self.toggle_basket),
            ('Float basket','copy','Ctrl+Shift+B',self.float_basket),
            ('Clear basket','close','Ctrl+Alt+B',self.clear_basket),
            ('Open terminal here','terminal','Ctrl+Alt+T  F9',self.terminal),
            ('Places','folder','Ctrl+P',self.places_menu),
            ('Pin or unpin folder','plus','Ctrl+D',self.pin),
            ('Toggle hidden files','file','Ctrl+H',self.toggle_hidden),
            ('New tab','plus','Ctrl+T',lambda:self.active.tabs.open()),
            ('Reopen tab','reload','Ctrl+Shift+T',lambda:self.active.tabs.reopen()),
            ('Folder history','disk','Alt+Down',lambda:self.active.history.toggle()),
            ('Git status, diff and log','git','Ctrl+G',self.git_view),
            ('New window','open','Ctrl+Alt+N',self.new_window),
            ('Join panes' if self.partner else 'Split panes','copy','Ctrl+Shift+S',self.detach),
            ('Layout and screens','settings','Ctrl+Shift+L',self.layout_menu),
            ('Updates','reload','',self.updates_menu),
            ('Refresh','reload','F5',self.refresh),
            ('Up one folder','up','Alt+Up  H',lambda:self.active.go(self.active.cwd.parent)),
            ('Back','back','Alt+Left',self.active.back),
            ('Open selection','open','Enter  L',lambda:self.invoke('Open')),
            ('Select all','verify','Ctrl+A',self.active.tree.selectAll),
            ('Clear selection','close','Ctrl+Shift+A',self.active.tree.deselect),
            ('Next row','plus','Down  J',lambda:self.active.step(1)),
            ('Previous row','minus','Up  K',lambda:self.active.step(-1)),
            ('Mixed view','disk','Ctrl+M',self.toggle_mixed),
            ('Show videos, images or all','file','Ctrl+Shift+I',self.cycle_media),
            ('Preview file','file','Space',self.preview),
            ('File details','file','Alt+Enter',self.properties),
            ('Context menu','settings','Shift+F10',self.contextMenu)]
        for sequence,name in self.actions:
            if name!='Float':
                items.append((('New ' if name in ('Folder','File') else '')+name,
                              self.glyphs[name],sequence,lambda n=name:self.invoke(n)))
        Commands(self,items).choose()

    def properties(self):
        rows=self.active.tree.selectionModel().selectedRows()
        if len(rows)!=1:return self.note('Select one file or folder.')
        dialog=Properties(self.active,rows[0])
        dialog.exec()
        dialog.deleteLater()

    def preview(self):
        index=self.active.tree.currentIndex()
        if not index.isValid() or self.active.model.rows[index.row()].folder:
            return self.note('Select a file to preview.')
        look=QuickLook(self.active)
        look.exec()
        look.deleteLater()
        self.activateWindow()
        self.active.tree.setFocus()

    def toggle_mixed(self):
        if self.job:
            return
        self.mixed = not self.mixed
        self.active.rail.mode(self.mixed)
        self.active.tree.setFocus()
        self.adapt()

    def cycle_media(self):
        if self.job:
            return
        if not self.mixed:
            self.toggle_mixed()
        self.active.model.cycle_media()
        self.active.tree.setFocus()
        self.active.stats()

    def direct(self, move):
        dest = self.other()
        paths = self.active.selected()
        if not dest or not paths:
            return self.note('Select items and open a second pane.')
        folder = dest.cwd
        self.start('Moving' if move else 'Copying',lambda progress:operations.transfer(paths,folder,move,progress))

    def switch(self):
        if self.mixed and not self.partner:
            self.toggle_mixed()
        if self.partner:
            self.partner.raise_()
            self.partner.activateWindow()
            self.partner.active.tree.setFocus()
        else:
            self.focus_number(1 if self.active is self.panes[0] and len(self.panes)>1 else 0)

    def git_view(self):
        self.active.repository()
        if self.active.repo:
            dialog=Repository(self.active)
            dialog.exec()
            dialog.deleteLater()
        else:self.note('No Git working tree in this folder.')

    def close_tab(self):
        if self.job or self.editor:
            return
        bar=self.active.tabs
        if bar.count()>1:
            bar.close_tab(bar.currentIndex())
        elif self.mixed:
            self.toggle_mixed()

    def new_window(self):
        Explorer([self.active.cwd]).show()

    def detach(self, screen=None):
        if self.job:
            return
        if self.mixed:
            self.toggle_mixed()
        if self.partner:
            return self.join()
        if len(self.panes) == 1:
            self.add(Browser(self, self.active.cwd, '02'))
            self.adapt()
            return
        pane = self.active
        number = pane.strip.number
        self.panes.remove(pane)
        self.activate(self.panes[0])
        self.panes[0].tree.setFocus()
        other = Explorer([], pane)
        pane.strip.number = number
        self.partner, other.partner = other, self
        targets = [s for s in QApplication.screens() if s != self.screen()]
        screen = screen or (targets[0] if targets else self.screen())
        rect = screen.availableGeometry()
        other.setScreen(screen)
        other.resize(min(rect.width(), 920), min(rect.height(), self.height()))
        other.move(rect.right()-other.width()+1, rect.top())
        self.adapt()
        other.adapt()
        other.show()
        other.active.tree.setFocus()

    def join(self):
        peer = self.partner
        if not peer or peer.job or peer.shelf:
            return self.note('Finish the other window’s task first.')
        if peer.mixed:
            peer.toggle_mixed()
        if self.mixed:
            self.toggle_mixed()
        self.partner = peer.partner = None
        moved = peer.panes.pop()
        first = moved.strip.number=='01'
        self.add(moved)
        if first:
            self.panes.reverse()
            self.split.insertWidget(0,moved)
        for i,pane in enumerate(self.panes):
            pane.strip.number = f'{i+1:02}'
            pane.strip.update()
        peer.close()
        self.split.setSizes([1, 1])
        self.adapt()

    def closeEvent(self, event):
        if self.editor:
            event.ignore()
            self.editor.send('<Esc>:confirm qall<CR>')
            return
        if self.job or self.shelf:
            event.ignore()
            return
        if self.partner:
            peer = self.partner
            self.partner = peer.partner = None
            peer.active.strip.number = '01'
            peer.adapt()
        self.places.stop()
        Explorer.windows.discard(self)
        if not Explorer.windows:
            Explorer.basket.clear()
            Explorer.cut = None
        event.accept()

    def note(self, message):
        self.status.setToolTip(message)
        self.status.setText(self.status.fontMetrics().elidedText(
            message, Qt.TextElideMode.ElideMiddle, max(260, self.status.width())))

    def warn(self, text):
        self.note(text)
        box = label(text, 14, cream)
        box.setWordWrap(True)
        box.setTextInteractionFlags(Qt.TextInteractionFlag.TextSelectableByMouse)
        self.prompt('Files', box, 'OK', 'verify')

    def start(self, title, work):
        if self.job:
            return
        self.note(title)
        self.job = Worker(work)
        self.job.progress.connect(self.note)
        self.job.finished.connect(self.finished)
        self.split.setEnabled(False)
        for control in self.tools + self.bottom + [self.sidebar]:
            control.setEnabled(False)
        self.cancel.show()
        self.job.start()

    def stop(self):
        if self.job:
            self.job.requestInterruption()
            self.note('Stopping…')
        elif self.active.history.isVisible():
            self.active.history.hide();self.active.tree.setFocus()
        elif self.active.path.hasFocus():
            self.active.reset_path()
        elif self.active.search.isVisible():
            self.active.dismiss()
        else:
            self.active.tree.reset_selection()
            self.active.tree.clearSelection()

    def finished(self):
        job, self.job = self.job, None
        self.cancel.hide()
        self.split.setEnabled(True)
        for control in self.tools + self.bottom + [self.sidebar]:
            control.setEnabled(True)
        self.refresh()
        self.active.tree.setFocus()
        if not job.error and job.message and job.message.endswith(' moved'):
            data = QApplication.clipboard().mimeData()
            if data and self.our_cut(data) and not any(os.path.lexists(p) for p in local_files(data)):
                QApplication.clipboard().clear()
                Explorer.cut = None
        if job.error:
            self.warn(job.error)
        else:
            self.note(job.message or 'Done')
            if job.message and len(job.message)==64 and all(c in '0123456789abcdef' for c in job.message):
                QApplication.clipboard().setText(job.message)
                self.note('SHA-256 copied    '+job.message)
        job.deleteLater()

    def refresh(self):
        self.places.scan()
        for pane in self.panes:
            while not pane.cwd.is_dir() and pane.cwd != pane.cwd.parent:
                pane.cwd = pane.cwd.parent
            pane.tabs.visited(pane.tabs.live.folder)
            pane.repository()
            pane.update_filter()
            pane.tree.setRootIndex(pane.model.setRootPath(str(pane.cwd)))
            pane.path.setText(str(pane.cwd))
            pane.stats()

    def toggle_hidden(self):
        self.settings.setValue('hidden', not self.settings.value('hidden',False,type=bool))
        for window in self.windows:
            window.refresh()

    def find(self):
        self.active.search.show()
        self.active.search.setFocus()
        self.active.search.selectAll()

    def pins(self):
        return self.settings.value('pins', [], type=list)

    def pin(self):
        self.places.pin(self.active.cwd)

    def places_menu(self):
        self.places.menu()

    def popup(self, menu, pos=None):
        menu.exec(pos or self.active.tree.mapToGlobal(self.active.tree.rect().topLeft()))
        menu.deleteLater()

    def updates_menu(self):
        menu = PressMenu(self, 'FILES   /   '+updates.VERSION, 'reload')
        enabled = self.settings.value('autoUpdate',True,type=bool)
        menu.addAction(icon('reload'),'Check for updates',lambda:updates.start(self,True))
        menu.addAction(icon('verify' if enabled else 'settings'),'Auto-update    '+('On' if enabled else 'Off'),
                       lambda:self.settings.setValue('autoUpdate',not enabled))
        self.popup(menu)

    def layout_menu(self):
        menu = PressMenu(self, 'WORKSPACE', 'settings')
        for mode in LAYOUTS:
            menu.addAction(icon('verify' if self.mode==mode else 'settings'),mode,
                           lambda checked=False,m=mode:self.set_layout(m))
        menu.addSeparator()
        menu.addAction(icon('verify' if self.mixed else 'disk'),'Mixed view    Ctrl+M',self.toggle_mixed)
        menu.addAction(icon('file'),'Videos / Images / All    Ctrl+Shift+I',self.cycle_media)
        menu.addAction(icon('open'),'New window',self.new_window)
        if len(self.panes)==2:
            for i,screen in enumerate(QApplication.screens(),1):
                title = f'Detach to {i}    {screen.name()}'
                menu.addAction(icon('win'),title,lambda checked=False,s=screen:self.detach(s))
        menu.addAction(icon('copy'),'Join panes' if self.partner else 'Toggle split',self.detach)
        menu.addAction(icon('file'),'Toggle hidden files    Ctrl+H',self.toggle_hidden)
        menu.addAction(icon('reload'),'Refresh    F5',self.refresh)
        menu.addSeparator()
        menu.addAction(icon('folder'),'Select missing names',self.missing)
        menu.addAction(icon('verify'),'Compare two files',self.compare)
        menu.addAction(icon('reload'),'Updates',self.updates_menu)
        self.popup(menu)

    def set_layout(self, mode):
        self.mode = mode
        self.focused = False
        self.settings.setValue('layout',mode)
        self.adapt()
        if mode=='Big screen' and self.sidebar.isHidden():
            self.note('Widen the window to show Places.')

    def menu(self, pos):
        paths = self.active.selected()
        menu = PressMenu(self, paths[0].name if len(paths)==1 else f'{len(paths)} SELECTED' if paths else self.active.cwd.name)
        if len(paths)==1 and paths[0].is_dir():
            path=paths[0]
            menu.addAction(icon('plus'),'Open in new tab',lambda:self.active.tabs.open(path))
            menu.addAction(icon('folder'),'Remove favorite' if str(path) in self.pins() else 'Add to favorites',
                           lambda:self.places.pin(path))
        if self.active.repo:menu.addAction(icon('git'),'Git    Ctrl+G',self.git_view)
        menu.addAction(icon('file'),'Details    Alt+Enter',self.properties).setEnabled(len(paths)==1)
        menu.addAction(icon('file'),'Preview\tSpace',self.preview).setEnabled(len(paths)==1)
        for seq, name in [('Return','Open')] + self.actions:
            if name in ('Copy','Folder','Float'):
                menu.addSeparator()
            title = 'New '+name.lower() if name in ('Folder','File') else name
            act = menu.addAction(icon(self.glyphs[name]),title+'\t'+seq, lambda checked=False,n=name:self.invoke(n))
            if name in ('Open','Rename','Nvim','SHA-256'):
                act.setEnabled(len(paths)==1)
            elif name not in ('File','Folder','Paste'):
                act.setEnabled(bool(paths))
        menu.addAction(icon('terminal'),'Terminal here',lambda:self.terminal())
        menu.addAction(icon('plus'),'Toggle basket\tCtrl+B',self.toggle_basket).setEnabled(bool(paths))
        self.popup(menu,pos)

    def open(self, path):
        path = Path(path)
        if path.is_dir():
            self.active.go(path)
        elif not QDesktopServices.openUrl(QUrl.fromLocalFile(str(path))):
            self.warn('No application opened '+str(path))

    def edit(self, path):
        if self.editor:
            return
        executable = shutil.which('nvim')
        if not path.is_file() or not executable:
            return self.warn('Choose a regular file and install Neovim on PATH.')
        from embedded import Editor
        self.editor = Editor(path,executable,button)
        self.stack.addWidget(self.editor)
        self.stack.setCurrentWidget(self.editor)
        self.basket_button.hide()
        self.editor.grid.closed.connect(self.leave_editor)
        self.editor.grid.setFocus()
        self.note('Ctrl+S   SAVE      Ctrl+Q   CLOSE      Space J   JUMP')
        self.editor.grid.proc.start()

    def leave_editor(self, error):
        page,self.editor = self.editor,None
        self.stack.setCurrentWidget(self.browser)
        self.stack.removeWidget(page)
        page.deleteLater()
        self.show_basket_count()
        self.active.tree.setFocus()
        self.active.model.reload()
        self.note(error or 'Ctrl+K   COMMANDS      F6   SWITCH PANE')

    def terminal(self):
        cwd = self.active.cwd
        if shutil.which('ghostty'):
            cmd = ['ghostty','--working-directory='+str(cwd)]
            if not WINDOWS:
                cmd.append('--gtk-single-instance=false')
        elif WINDOWS:
            cmd = ['wt.exe','-d',str(cwd)] if shutil.which('wt.exe') else [str(Path(os.environ['SystemRoot'])/'System32/WindowsPowerShell/v1.0/powershell.exe'),'-NoProfile']
        else:
            return self.warn('Install Ghostty on PATH to open a terminal here.')
        try:
            subprocess.Popen(cmd, cwd=cwd, creationflags=subprocess.CREATE_NEW_CONSOLE if WINDOWS else 0)
        except OSError as exc:
            self.warn(str(exc))

    def show_basket_count(self):
        self.basket_button.setVisible(bool(self.basket) and not self.editor)
        self.basket_button.setText(f'BASKET  {len(self.basket):02}')
        self.basket_button.setToolTip('Float basket    Ctrl+Shift+B\n' +
                                      '\n'.join(str(p) for p in list(self.basket)[:10]))

    def toggle_basket(self):
        paths = self.active.selected()
        if not paths:
            return self.note('Select files or folders first.')
        if all(path in self.basket for path in paths):
            for path in paths:
                self.basket.pop(path)
        else:
            self.basket.update(dict.fromkeys(paths))
        for window in self.windows:
            window.show_basket_count()
        self.note('Ctrl+Shift+B   FLOAT BASKET     Ctrl+Alt+B   CLEAR' if self.basket else 'Basket empty')

    def clear_basket(self):
        self.basket.clear()
        for window in self.windows:
            window.show_basket_count()
        self.note('Basket empty')

    def float_basket(self):
        if not self.basket:
            return self.note('Use Ctrl+B to add a selection to the basket.')
        missing = [p for p in self.basket if not os.path.lexists(p)]
        if missing:
            return self.warn(f'Unavailable item: {missing[0]}\nClear the basket with Ctrl+Alt+B and add the files again.')
        self.show_shelf(list(self.basket))

    def float_selection(self):
        self.show_shelf(self.active.selected())

    def show_shelf(self, paths):
        if self.job or self.shelf:
            return
        if not paths:
            return self.note('Select files or folders first.')
        self.shelf = Shelf(self, paths)
        self.shelf.park()

    def receive(self, paths, move=False):
        if paths:
            dest = self.active.cwd
            self.start('Moving' if move else 'Copying', lambda progress:operations.transfer(paths,dest,move,progress))
        else:
            self.note('Copy local files first.')

    @staticmethod
    def our_cut(data):
        return Explorer.cut is not None and Explorer.cut == (bytes(data.data(COPY_TOKEN)), local_files(data))

    def invoke(self, name):
        if self.job:
            return
        paths = self.active.selected()
        clipboard = QApplication.clipboard()
        if name == 'Paste':
            data = clipboard.mimeData()
            return self.receive(local_files(data), self.our_cut(data)) if data else None
        if name in ('File', 'Folder', 'Rename'):
            return self.create(name,paths)
        if not paths:
            return self.note('Select files or folders first.')
        if name == 'Float':
            return self.float_selection()
        if name in ('Copy','Cut'):
            data = payload(paths)
            Explorer.cut = None
            if name=='Cut':
                token = secrets.token_bytes(16)
                Explorer.cut = (token,paths)
                data.setData(COPY_TOKEN,token)
            clipboard.setMimeData(data)
            return self.note(f'{name}    /    {len(paths)} selected')
        if name == 'Copy path':
            clipboard.setText('\n'.join(str(p) for p in paths))
            return self.note('Paths copied')
        if name == 'Trash':
            return self.trash(paths)
        if len(paths)!=1:
            return self.note('Select one file.')
        if name=='Open':
            self.open(paths[0])
        elif name=='Nvim':
            self.edit(paths[0])
        elif name=='SHA-256':
            self.start('Calculating SHA-256',lambda progress:operations.digest(paths[0]))

    def create(self, name, paths):
        if name=='Rename' and len(paths)!=1:
            return self.note('Select one item to rename.')
        old = paths[0].name if name=='Rename' else ''
        field = fields.PressLine(old)
        field.selectAll()
        if not self.prompt(name if old else 'New '+name.lower(), field, 'OK','rename' if old else 'plus'):
            return
        try:
            target = operations.child(self.active.cwd,field.text())
            if old:
                if paths[0] != target:
                    operations.rename(paths[0],target)
            elif name=='File':
                target.touch(exist_ok=False)
            else:
                target.mkdir()
        except (ValueError,OSError) as exc:
            self.warn(str(exc))

    def trash(self, paths):
        if any(not p.is_symlink() and p.is_mount() for p in paths):
            return self.warn('Cannot trash a mounted volume.')
        detail = '\n'.join(str(p) for p in paths[:4])
        dialog = Confirm(self,f'TRASH {len(paths)} ITEM(S)?',detail,'TRASH','delete',warning=True)
        accepted = dialog.exec()
        dialog.deleteLater()
        self.activateWindow()
        if accepted:
            def work(progress):
                for path in paths:
                    operations.check()
                    if not QFile.moveToTrash(str(path))[0]:
                        raise OSError('Trash unavailable for '+str(path))
                return 'Moved to trash'
            self.start('Moving to trash',work)

    def other(self):
        if self.partner:
            return self.partner.active
        return next((p for p in self.panes if p is not self.active),None)

    def missing(self):
        other = self.other()
        if not other:
            return self.note('Open a second pane first.')
        pane = self.active
        selection = QItemSelection()
        root = pane.tree.rootIndex()
        if pane.model.token or other.model.token:
            return self.note('Wait for both folders to finish loading.')
        names={os.path.normcase(r.name) for r in other.model.all}
        first=None
        total=0
        for i,row in enumerate(pane.model.rows):
            if os.path.normcase(row.name) not in names:
                total+=1
                if first is None:
                    first=i
            elif first is not None:
                selection.select(pane.model.index(first,0),pane.model.index(i-1,3))
                first=None
        if first is not None:
            selection.select(pane.model.index(first,0),pane.model.index(pane.model.rowCount(root)-1,3))
        pane.tree.selectionModel().select(selection,QItemSelectionModel.SelectionFlag.ClearAndSelect)
        self.note(f'{total} visible names absent from the other folder')

    def compare(self):
        paths = self.active.selected()
        if len(paths)==1 and self.other():
            paths += self.other().selected()
        if len(paths)!=2:
            return self.note('Select two files together or one per pane.')
        def work(progress):
            return 'Identical contents' if operations.digest(paths[0])==operations.digest(paths[1]) else 'Different contents'
        self.start('Comparing SHA-256',work)


def main():
    app = application()
    app.setApplicationName('Aridlin Files')
    app.setStyleSheet(app.styleSheet()+FILE_STYLE)
    fields.install(app)
    paths = [Path(p).expanduser().absolute() for p in sys.argv[1:3]]
    if not paths:
        downloads = Path(QStandardPaths.writableLocation(QStandardPaths.StandardLocation.DownloadLocation))
        paths = [Path.home(), downloads if downloads.is_dir() else Path.home()]
    win = Explorer(paths)
    win.show()
    updates.start(win)
    code = app.exec()
    sip.delete(app)
    return code


if __name__ == '__main__':
    sys.exit(main())
