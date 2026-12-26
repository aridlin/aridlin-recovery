"""Explicit, read-only local Git inspection with bounded output."""
from PyQt6.QtCore import QProcess,QTimer
from PyQt6.QtWidgets import QPlainTextEdit,QVBoxLayout,QHBoxLayout
from instruments import Key,font,leaf
from components import label
from pressdialog import PressDialog


class Repository(PressDialog):
    def __init__(self,pane):
        super().__init__(pane)
        self.pane=pane
        self.root=pane.repo
        self.resize(min(910,pane.owner.width()-40),min(680,pane.owner.height()-42))
        layout=QVBoxLayout(self)
        layout.setContentsMargins(22,28,24,18)
        layout.addWidget(label('GIT    /    '+self.root.name,18,leaf))
        self.branch=label(str(self.root),12)
        layout.addWidget(self.branch)
        row=QHBoxLayout()
        layout.addLayout(row)
        self.actions={
            'Status':['status','--porcelain=v1','--branch','-z'],
            'Diff':['diff','--no-ext-diff','--no-textconv'],
            'Staged':['diff','--cached','--no-ext-diff','--no-textconv'],
            'History':['log','-50','--date=short','--pretty=format:%h   %ad   %s'],
        }
        for title in self.actions:
            row.addWidget(Key(title.upper(),lambda n=title:self.load(n),'file',mini=True))
        self.output=QPlainTextEdit()
        self.output.setReadOnly(True)
        self.output.setLineWrapMode(QPlainTextEdit.LineWrapMode.NoWrap)
        self.output.setFont(font(14))
        self.output.setStyleSheet('background:#092c1a;color:#f4f1d9;padding:12px')
        layout.addWidget(self.output)
        layout.addWidget(Key('CLOSE',self.reject,'close',mini=True))
        self.proc=None
        self.load('Status')

    def load(self,name):
        if self.proc:self.proc.kill()
        proc=self.proc=QProcess(self)
        proc.setWorkingDirectory(str(self.root))
        proc.setProcessChannelMode(QProcess.ProcessChannelMode.MergedChannels)
        self.output.setPlainText('Reading…')
        raw=bytearray()
        def receive():
            raw.extend(bytes(proc.readAllStandardOutput())[:1048577-len(raw)])
            if len(raw)>1048576:proc.kill()
        def finish(code,*args):
            if self.proc!=proc:return
            receive()
            text=raw.decode('utf-8','replace')
            if len(raw)>1048576:
                text=text.replace('\0','\n')+'\nOutput limited to 1 MiB'
            elif name=='Status' and not code:
                fields=text.rstrip('\0').split('\0')
                self.branch.setText(fields[0].removeprefix('## '))
                status={}
                lines=[]
                skip=False
                kinds={'M':'Modified','D':'Deleted','?':'Untracked','R':'Renamed','A':'Added','U':'Conflict','C':'Copied'}
                for item in fields[1:]:
                    if skip:skip=False;continue
                    flags=item[:2]
                    skip=any(c in flags for c in 'RC')
                    path=item[3:]
                    kind=kinds.get(flags.strip()[:1],flags)
                    lines.append(f'{flags}    {kind:12}    {path}')
                    full=self.root/path
                    if full.is_relative_to(self.pane.cwd):
                        parts=full.relative_to(self.pane.cwd).parts
                        if parts:status[parts[0]]=kind if len(parts)==1 else 'Changed'
                self.pane.changes=status
                self.pane.tree.viewport().update()
                text='\n'.join(lines) or 'Working tree clean'
            self.output.setPlainText(text or ('Git command failed' if code else 'No changes'))
        proc.readyReadStandardOutput.connect(receive)
        proc.finished.connect(finish)
        proc.errorOccurred.connect(lambda error:self.output.setPlainText('Install Git to inspect this folder.')
                                   if error==QProcess.ProcessError.FailedToStart and proc==self.proc else None)
        proc.start('git',['--no-pager','--no-optional-locks','-c','core.fsmonitor=false','-c','color.ui=false',
                          *self.actions[name]])
        timeout=QTimer(proc)
        timeout.setSingleShot(True)
        timeout.timeout.connect(proc.kill)
        timeout.start(15000)

    def done(self,result):
        if self.proc:
            self.proc.kill()
            self.proc.waitForFinished(500)
            self.proc=None
        super().done(result)
