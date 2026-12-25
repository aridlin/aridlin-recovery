"""Confirmation and configuration sheets for the two NTFS recovery paths."""
import hashlib
from pathlib import Path
from PyQt6.QtCore import Qt
from PyQt6.QtWidgets import QCheckBox, QFileDialog, QHBoxLayout, QVBoxLayout
from accountview import caption
from instruments import Key, cream, leaf, mint
from ntfs_repair import LIMIT, validate_source
from pressdialog import PressDialog


def toggle(text, checked=False):
    option = QCheckBox(text)
    option.setChecked(checked)
    option.setStyleSheet("""
        QCheckBox {color:#f4f1d9; spacing:12px; padding:6px; background:#092c1a}
        QCheckBox:focus, QCheckBox:hover {background:#155835}
        QCheckBox::indicator {width:13px;height:13px;border:2px solid #82ad91}
        QCheckBox::indicator:checked {background:#86ee76;border:2px solid #031c10}
    """)
    return option


class Sheet(PressDialog):
    def __init__(self,parent,title,warning=False):
        super().__init__(parent,warning)
        self.setWindowTitle(title)
        self.setFixedWidth(min(670,parent.screen().availableGeometry().width()-60))
        self.box = QVBoxLayout(self)
        self.box.setContentsMargins(25,24,32,22)
        self.box.setSpacing(12)
        self.box.addWidget(caption(title.upper(),25,cream,True))

    def text(self,text,color=mint):
        line=caption(text,13,color)
        line.setWordWrap(True)
        self.box.addWidget(line)
        return line

    def actions(self,name,kind):
        row=QHBoxLayout()
        cancel=Key('CANCEL',self.reject,'close')
        cancel.setDefault(True)
        cancel.setFocus()
        self.confirm=Key(name,self.accept,kind)
        self.confirm.setAutoDefault(False)
        row.addWidget(cancel)
        row.addWidget(self.confirm)
        self.box.addLayout(row)


class FollowupSheet(Sheet):
    def __init__(self,parent,state):
        super().__init__(parent,'Windows follow-up')
        self.state=state
        flag='DIRTY' if state['dirty'] else 'CLEAR'
        self.text(f"{state['path']}    /    {state['uuid']}    /    DIRTY BIT  {flag}",leaf)
        self.text('Create or replace ARIDLOG / Prepare-NTFS.bat. Run it manually as administrator on the selected Windows installation.')
        self.repair=toggle('Offer CHKDSK repair when dirty',state['dirty'])
        if state['dirty']:
            self.box.addWidget(self.repair)
        self.scan=toggle('Scan with CHKDSK before finishing',True)
        self.shutdown=toggle('Offer a full shutdown after a clean check',True)
        self.box.addWidget(self.scan)
        self.box.addWidget(self.shutdown)
        self.preview=self.text('',cream)
        self.actions('WRITE TO USB','usb')
        for switch in (self.repair,self.scan,self.shutdown):
            switch.toggled.connect(self.updatePreview)
        self.updatePreview()

    def updatePreview(self):
        names=[name for name,enabled in self.choices().items() if enabled]
        self.preview.setText('Volume check   /   '+'   /   '.join(names) if names else 'Choose an action.')
        self.confirm.setEnabled(bool(names))

    def choices(self):
        return dict(repair=self.repair.isChecked(),scan=self.scan.isChecked(),shutdown=self.shutdown.isChecked())


class SourceSheet(Sheet):
    def __init__(self,parent,review):
        super().__init__(parent,'Replace boot file')
        self.review=review
        self.text(review['path']+'    /    '+review['name'],leaf)
        self.text('Current SHA-256   '+review['old'])
        self.text('Choose a trusted file from the same x64 Windows build and update level. The format check cannot verify its publisher or version.',cream)
        self.box.addWidget(Key('CHOOSE FILE',self.choose,'folder'))
        self.selected=self.text('No replacement selected.')
        self.actions('REVIEW REPAIR','verify')
        self.confirm.setEnabled(False)

    def choose(self):
        expected=Path(self.review['name']).name
        name,_=QFileDialog.getOpenFileName(self,'Select '+expected,'/run/media/live',expected+' ('+expected+');;All files (*)')
        if not name:return
        self.confirm.setEnabled(False)
        path=Path(name)
        try:
            if path.name.casefold()!=expected.casefold() or not path.is_file():
                raise ValueError('Select a regular file named '+expected)
            with path.open('rb') as stream:
                self.data=stream.read(LIMIT+1)
            validate_source(self.review['name'],self.data)
            self.sha=hashlib.sha256(self.data).hexdigest()
            if self.sha==self.review['old']:
                raise ValueError('The files already match.')
        except (ValueError,OSError) as exc:
            self.selected.setText(str(exc))
            return
        self.selected.setText(name+'\nSHA-256   '+self.sha)
        self.confirm.setEnabled(True)


def accept_risk(parent,title,message,button):
    dialog=Sheet(parent,title,True)
    dialog.text(message,'#ffc4b7')
    dialog.actions(button,'verify')
    return dialog.exec()
