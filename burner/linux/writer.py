"""Desktop frontend for the Aridlin hybrid USB writer."""
import os
from pathlib import Path
import re
import subprocess
import sys

from PyQt6.QtCore import Qt, QThread, QTimer, pyqtSignal
from PyQt6.QtGui import QColor, QFontDatabase, QPainter, QPen, QPixmap, QRegion
from PyQt6.QtWidgets import (QApplication,QComboBox,QFileDialog,QHBoxLayout,QLabel,
                             QLineEdit,QVBoxLayout,QWidget)

import worker

HERE = Path(__file__).resolve().parent
if not (HERE/'instruments.py').exists():
    sys.path.insert(0,str(HERE.parents[1]/'live'))
from instruments import Frame, Key, Meter, art, bg, cream, dark, font, leaf, line, mint, poly, screenprint
from pressdialog import PressDialog
import fields


def sidecar(path):
    checksum = Path(str(path)+'.sha256')
    if not os.path.lexists(checksum):
        return ''
    if not checksum.is_file() or checksum.stat().st_size>4096:
        raise ValueError('Invalid SHA-256 sidecar.')
    words = checksum.read_text().split()
    if not words or not re.fullmatch('[a-fA-F0-9]{64}',words[0]):
        raise ValueError('Invalid SHA-256 sidecar.')
    return words[0].lower()


def label(text,size=14,color=cream,display=False):
    item = QLabel(text)
    item.setTextFormat(Qt.TextFormat.PlainText)
    item.setFont(font(size,True,display))
    item.setStyleSheet('color:'+color)
    return item


class Banner(QWidget):
    def __init__(self):
        super().__init__()
        self.setFixedHeight(132)
        self.back = QPixmap(str(art/'press_ground.png'))
        self.dots = screenprint(256,132,bg)
        self.phase = 0
        self.timer = QTimer(self)
        self.timer.timeout.connect(self.advance)
        self.timer.start(60)

    def advance(self):
        self.phase = (self.phase+3)%180
        self.update(self.width()-280,0,280,self.height())

    def paintEvent(self,event):
        p = QPainter(self)
        w,h = self.width(),self.height()
        p.fillRect(self.rect(),QColor(dark))
        p.drawPixmap(w-500,0,500,300,self.back)
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(QColor(leaf))
        p.drawPolygon(poly([(0,0),(w-238,0),(w-348,h),(0,h)]))
        p.setOpacity(.63)
        p.save()
        p.setClipRegion(QRegion(poly([(w-460,0),(w-238,0),(w-348,h),(w-545,h)]).toPolygon()))
        p.drawPixmap(w-484,0,self.dots)
        p.restore()
        p.setOpacity(1)
        p.setPen(QColor(bg))
        p.setFont(font(14,True))
        p.drawText(21,32,'ARIDLIN   /   RECOVERY')
        p.setFont(font(46,True,True))
        p.drawText(18,88,'USB WRITER')
        for x in range(22,310,6):
            p.fillRect(x,105,1+x%5,9,QColor(bg))
        p.translate(w-136,65)
        p.rotate(-16)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        p.setPen(QPen(QColor(bg),3))
        p.setBrush(QColor(cream))
        p.drawRect(20,-25,70,43)
        p.fillRect(22,12,66,5,QColor(leaf))
        for y in (-18,0):
            p.fillRect(63,y,14,9,QColor(bg))
        p.setBrush(QColor(line))
        p.drawPolygon(poly([(-91,20),(35,22),(40,37),(-74,37)]))
        p.setBrush(QColor(bg))
        p.setPen(QPen(QColor(leaf),2))
        p.drawPolygon(poly([(-92,-12),(-76,-30),(34,-30),(34,29),(-76,29),(-92,12)]))
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(QColor(leaf))
        for x in (-53,-35,-17):
            p.drawPolygon(poly([(x,16),(x+14,-16),(x+25,-16),(x+11,16)]))
        for i in range(5):
            p.fillRect(24,-19+i*8,4,5,QColor(cream if self.phase//36==i else line))
        p.end()


class Task(QThread):
    progress = pyqtSignal(str,int)
    def __init__(self,path,target=None,checksum=None):
        super().__init__()
        self.path,self.target,self.checksum = path,target,checksum
        self.error = ''
        self.info = None

    def run(self):
        try:
            if not self.path.is_file():
                raise ValueError('Choose a regular ISO file.')
            with self.path.open('rb') as source:
                if not self.target:
                    expected = sidecar(self.path)
                    size,digest = worker.inspect_image(source,expected,
                        lambda v:self.progress.emit('Checking',int(v*100)))
                    self.info = size,digest,os.fstat(source.fileno()).st_dev,bool(expected)
                    return
                name,seq = self.target
                cmd = ['/usr/bin/pkexec','--disable-internal-agent','/usr/bin/python3',
                       '-IS',str(HERE/'worker.py'),name,str(seq),self.checksum]
                with subprocess.Popen(cmd,stdin=source,stdout=subprocess.PIPE,
                                      stderr=subprocess.STDOUT,text=True,errors='replace') as proc:
                    message = ''
                    for row in proc.stdout:
                        step = re.fullmatch(r'(Checking|Writing|Verifying) (\d+)',row.strip())
                        if step:
                            self.progress.emit(step[1],int(step[2]))
                        elif row.strip():
                            message = row.strip()
                    if proc.wait():
                        raise ValueError(message or 'USB write was not authorized or failed.')
        except Exception as exc:
            self.error = str(exc)


class Writer(Frame):
    def __init__(self):
        super().__init__()
        self.setWindowTitle('Aridlin USB Writer')
        self.resize(880,620)
        self.setMinimumSize(740,570)
        self.info = self.path = self.task = None
        box = QVBoxLayout(self)
        box.setContentsMargins(30,14,30,11)
        box.setSpacing(10)
        head = QHBoxLayout()
        head.setContentsMargins(53,0,0,0)
        head.addWidget(label('ARIDLIN',20,cream,True))
        head.addStretch()
        head.addWidget(label('LINUX    /    x86_64',12,mint))
        box.addLayout(head)
        box.addSpacing(25)
        box.addWidget(Banner())
        box.addSpacing(4)
        self.image = label('Choose the Aridlin recovery ISO',15)
        self.digest = label('',12,mint)
        self.destination = QComboBox()
        self.destination.setMinimumHeight(42)
        self.destination.setSizeAdjustPolicy(QComboBox.SizeAdjustPolicy.AdjustToMinimumContentsLengthWithIcon)
        self.destination.currentIndexChanged.connect(self.updateWrite)
        self.choose = Key('CHOOSE ISO',self.select,'file')
        self.refresh = Key('REFRESH',self.scan,'reload')
        for title,field,action in [('01    RECOVERY IMAGE',self.image,self.choose),
                                   ('02    REMOVABLE USB',self.destination,self.refresh)]:
            box.addWidget(label(title,13,leaf))
            row = QHBoxLayout()
            row.addWidget(field,1)
            action.setFixedWidth(166)
            row.addWidget(action)
            box.addLayout(row)
            if field == self.image:
                box.addWidget(self.digest)
        box.addStretch()
        self.status = label('Select an image to check its partitions and SHA-256.',13,mint)
        self.status.setWordWrap(True)
        self.meter = Meter()
        box.addWidget(self.status)
        box.addWidget(self.meter)
        box.addSpacing(9)
        bottom = QHBoxLayout()
        bottom.addWidget(label('The selected disk will be erased.',14))
        bottom.addStretch()
        self.write = Key('WRITE USB',self.confirm,'usb',primary=True)
        self.write.setFixedSize(206,43)
        bottom.addWidget(self.write)
        box.addLayout(bottom)
        self.printed = screenprint(298,88,leaf)
        self.scan()

    def paintEvent(self,event):
        super().paintEvent(event)
        p = QPainter(self)
        p.setOpacity(.17)
        p.drawPixmap(self.width()-328,self.height()-175,self.printed)
        p.end()

    def updateWrite(self):
        self.write.setEnabled(bool(self.info and not self.task and self.destination.currentData()))

    def scan(self):
        self.destination.clear()
        self.destination.addItem('Select a removable USB disk')
        size,_,dev,_ = self.info or (0,'',0,False)
        for node in sorted(worker.SYS.glob('sd*')):
            try:
                _,seq,capacity,model = worker.identity(node.name,size,dev)
            except (OSError,ValueError):
                continue
            self.destination.addItem(f'/dev/{node.name}   /   {model}   /   {capacity/1e9:.1f} GB',
                                     (node.name,seq))
        if self.destination.count()==1:
            self.destination.setItemText(0,'No eligible USB disk. Insert or unmount one.')
        self.updateWrite()

    def select(self):
        value,_ = QFileDialog.getOpenFileName(self,'Recovery image','','Aridlin recovery (*.iso)')
        if value:
            self.load(Path(value))

    def load(self,path):
        self.path = path
        self.image.setText(self.image.fontMetrics().elidedText(path.name,Qt.TextElideMode.ElideMiddle,450))
        self.image.setToolTip(str(path))
        self.info = None
        self.digest.clear()
        self.start(Task(path))

    def confirm(self):
        target = self.destination.currentData()
        if not self.info or not target or self.task:
            return
        device = '/dev/'+target[0]
        dialog = PressDialog(self,warning=True)
        dialog.setMinimumWidth(530)
        box = QVBoxLayout(dialog)
        box.setContentsMargins(26,27,26,26)
        box.setSpacing(14)
        box.addWidget(label('ERASE USB DISK',28,'#ff9281',True))
        box.addWidget(label(self.destination.currentText(),15))
        box.addWidget(label('All partitions and files on this device will be lost.'))
        box.addWidget(label('Type '+device+' to confirm.',14,'#ff9281'))
        field = QLineEdit()
        field.setMaxLength(32)
        box.addWidget(field)
        row = QHBoxLayout()
        cancel = Key('CANCEL',dialog.reject,'close')
        accept = Key('ERASE AND WRITE',dialog.accept,'usb')
        cancel.setDefault(True)
        accept.setEnabled(False)
        field.textChanged.connect(lambda value:accept.setEnabled(value==device))
        row.addWidget(cancel)
        row.addWidget(accept)
        box.addLayout(row)
        field.setFocus()
        if dialog.exec() and field.text()==device:
            self.start(Task(self.path,target,self.info[1]))
        dialog.deleteLater()

    def start(self,task):
        self.task = task
        for widget in (self.choose,self.destination,self.refresh,self.write):
            widget.setEnabled(False)
        self.status.setText('Waiting for authorization…' if task.target else 'Checking image…')
        self.meter.set(0)
        task.progress.connect(self.progress)
        task.finished.connect(self.finished)
        task.start()

    def progress(self,stage,value):
        self.status.setText(f'{stage}   /   {value}%')
        self.meter.set(value/100)

    def finished(self):
        job,self.task = self.task,None
        if job.error:
            self.meter.set(0)
            self.status.setText(job.error[:140])
        elif job.target:
            self.status.setText('Write complete. Every image byte was read back and verified.')
        else:
            self.info = job.info
            size,digest,_,checked = self.info
            self.digest.setText('SHA-256    '+digest)
            self.digest.setTextInteractionFlags(Qt.TextInteractionFlag.TextSelectableByMouse)
            self.status.setText(f'{size/1e9:.2f} GB   /   4 partitions   /   '+
                                ('SHA-256 matched' if checked else 'No sidecar. Verify SHA-256 before writing.'))
        for widget in (self.choose,self.destination,self.refresh):
            widget.setEnabled(True)
        self.scan()
        job.deleteLater()

    def closeEvent(self,event):
        if self.task:
            event.ignore()
        else:
            event.accept()


def main():
    if os.geteuid()==0:
        sys.exit('Run the writer as your desktop user.')
    app = QApplication(['aridlin-usb'])
    app.setStyle('Fusion')
    fields.install(app)
    for f in art.glob('*.ttf'):
        QFontDatabase.addApplicationFont(str(f))
    app.setFont(font(14))
    app.setStyleSheet('QComboBox,QLineEdit,QAbstractItemView {background:#092c1a;color:#f4f1d9;'
                      'border:1px solid #216c41;selection-color:#031c10;selection-background-color:#86ee76;padding:8px}')
    window = Writer()
    window.show()
    if len(sys.argv)==2:
        window.load(Path(sys.argv[1]))
    sys.exit(app.exec())


if __name__ == '__main__':
    main()
