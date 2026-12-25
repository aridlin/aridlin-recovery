"""Confirmation and configuration sheets for the two NTFS recovery paths."""
from PyQt6.QtCore import Qt
from PyQt6.QtWidgets import QCheckBox, QHBoxLayout, QVBoxLayout
from accountview import caption
from instruments import Key, cream, leaf, mint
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


def accept_risk(parent,title,message,button):
    dialog=Sheet(parent,title,True)
    dialog.text(message,'#ffc4b7')
    dialog.actions(button,'verify')
    return dialog.exec()
