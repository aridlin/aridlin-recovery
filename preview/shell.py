"""Small command interpreter over Session. No system shell or program dispatch."""
import shlex
from PyQt6.QtCore import Qt
from PyQt6.QtGui import QKeySequence,QShortcut
from PyQt6.QtWidgets import QVBoxLayout,QHBoxLayout,QLineEdit,QPlainTextEdit
from instruments import Key,leaf,font
from pressdialog import PressDialog
from workspace import label
from session import DRIVES,ROOT
from browser import edit


class Terminal(PressDialog):
    def __init__(self,parent,session,cwd,locked):
        super().__init__(parent)
        self.session=session
        self.cwd=cwd
        self.locked=locked
        self.history=[]
        self.index=0
        self.resize(min(910,parent.width()),min(565,parent.height()))
        stack=QVBoxLayout(self)
        stack.setContentsMargins(25,27,34,22)
        top=QHBoxLayout()
        top.addWidget(label('ARIDLIN    /    SHELL',20,leaf,True,True))
        top.addStretch()
        top.addWidget(Key('CLOSE',self.reject,'close',mini=True))
        stack.addLayout(top)
        self.log=QPlainTextEdit()
        self.log.setFont(font(15))
        self.log.setReadOnly(True)
        self.log.setMaximumBlockCount(400)
        self.log.setTabChangesFocus(True)
        stack.addWidget(self.log)
        self.prompt=label('',14,leaf,True)
        stack.addWidget(self.prompt)
        self.entry=QLineEdit()
        self.entry.setAccessibleName('Command')
        self.entry.setPlaceholderText('❯  help')
        self.entry.returnPressed.connect(self.enter)
        stack.addWidget(self.entry)
        self.entry.setFocus()
        for key,direction in (('Up',-1),('Down',1)):
            shortcut=QShortcut(QKeySequence(key),self.entry,activated=lambda step=direction:self.recall(step))
            shortcut.setContext(Qt.ShortcutContext.WidgetShortcut)
        QShortcut(QKeySequence('Ctrl+L'),self,activated=self.log.clear)
        self.log.setPlainText(self.execute('lsblk')+'\n\n'+self.execute('help'))
        self.updatePrompt()

    def updatePrompt(self):
        self.prompt.setText('live@aridlin    /    '+str(self.cwd))

    def recall(self,step):
        self.index=min(len(self.history),max(0,self.index+step))
        self.entry.setText((self.history+[''])[self.index])

    def enter(self):
        raw=self.entry.text().strip()
        if not raw:return
        self.entry.clear()
        self.history.append(raw)
        self.index=len(self.history)
        self.log.appendPlainText('❯  '+raw)
        try:result=self.execute(raw)
        except ValueError as exc:result=str(exc)
        if result:self.log.appendPlainText(result)
        self.updatePrompt()

    def execute(self,raw):
        parts=shlex.split(raw)
        if not parts:return
        command,*args=parts
        path=self.session.resolve(self.cwd,' '.join(a for a in args if not a.startswith('-')) or '.')
        if command=='exit':self.reject()
        elif command=='clear':self.log.clear()
        elif command=='help':return 'ls   cd   pwd   cat   nvim   lsblk   ip   whoami   uname   history   clear   exit'
        elif command=='echo':return ' '.join(args)
        elif command=='history':return '\n'.join(self.history)
        elif command=='whoami':return 'live'
        elif command=='uname':return 'Linux aridlin 6.18.6-arch1-1 x86_64'
        elif command=='pwd':return str(self.cwd)
        elif command=='ip':
            return '\n'.join(filter(None,['lo    UP    127.0.0.1/8','enp4s0    UP    192.0.2.24/24' if self.session.ethernet else '',
                                         'wlan0    UP    192.0.2.45/24' if self.session.wifi else '']))
        elif command in ('lsblk','df'):
            return '\n'.join(f"{d['path']:18} {d['fstype']:8} {d['size']:>5}    {d['label']}" for d in DRIVES)
        elif command.lower().endswith('hid.bat'):return self.session.nodes.get(ROOT/'ARIDTOOLS/HID.bat','File missing')
        elif command not in ('ls','cd','cat','nvim'):return 'Unknown command. Type help for commands.'
        elif path not in self.session.nodes:return 'No such file or folder'
        elif command=='ls':return '   '.join(p.name+('/' if self.session.nodes[p] is None else '') for p in self.session.children(path)) or path.name
        elif command=='cd':
            if self.session.nodes[path] is not None:return 'Not a folder'
            self.cwd=path if args else ROOT
        elif self.session.nodes[path] is None:return 'Choose a file'
        elif command=='cat':return self.session.nodes[path]
        elif path.parts[1]==self.locked:return 'Read only'
        else:edit(self,self.session,path)
