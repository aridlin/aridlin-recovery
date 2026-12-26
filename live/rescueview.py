"""Rescue progress from real mapfile events or the isolated preview session."""
from PyQt6.QtCore import Qt
from PyQt6.QtGui import QPainter,QColor
from PyQt6.QtWidgets import QComboBox,QVBoxLayout,QHBoxLayout,QWidget
from instruments import Key,leaf,mint,cream,line,dark,bg,font
from accountview import caption
from ntfs_ui import Sheet
from diagnosis import size
from rescuemap import STATES,blank

COLORS={'+':leaf,'?':line,'*':'#ffb667','/':'#ffcd97','-':'#ff8277'}


class Surface(QWidget):
    def __init__(self):
        super().__init__()
        self.setMinimumHeight(78)
        self.grid='?'*256
        self.setAccessibleName('Disk surface in source order')

    def paintEvent(self,event):
        p=QPainter(self)
        w,h=self.width(),self.height()
        cols=64 if w>=840 else 32
        rows=len(self.grid)//cols
        p.fillRect(self.rect(),QColor(bg))
        for index,state in enumerate(self.grid):
            y,x=divmod(index,cols)
            x1,y1=x*w//cols,y*h//rows
            x2,y2=(x+1)*w//cols,(y+1)*h//rows
            tint=QColor(COLORS[state])
            p.fillRect(x1,y1,x2-x1-2,y2-y1-2,QColor(dark))
            if state in '+-':
                p.fillRect(x1,y1,x2-x1-2,y2-y1-2,tint)
            else:
                for j in range(y1+1,y2-2,3):
                    for i in range(x1+1+(j%2),x2-2,3):
                        p.fillRect(i,j,2,2,tint)
        p.end()


def page(c):
    box=c.page('Disk rescue')
    def field(name):
        row=QHBoxLayout()
        tag=caption(name,12,leaf)
        tag.setFixedWidth(84)
        row.addWidget(tag)
        combo=QComboBox()
        combo.setAccessibleName(name)
        combo.setSizeAdjustPolicy(combo.SizeAdjustPolicy.AdjustToMinimumContentsLengthWithIcon)
        row.addWidget(combo,1)
        box.addLayout(row)
        return combo
    c.rescueSource=field('SOURCE')
    c.rescueTarget=field('SAVE TO')
    actions=QHBoxLayout()
    c.rescueStart=Key('NEW IMAGE',lambda:review(c,False),'disk',mini=True)
    c.rescueResume=Key('RESUME',lambda:review(c,True),'history',mini=True)
    for button in (c.rescueStart,c.rescueResume,Key('RESCAN',c.rescueList,'reload',mini=True)):
        actions.addWidget(button)
    box.addLayout(actions)
    def targets():
        c.rescueTarget.clear()
        source=c.rescueSource.currentData()
        if source:
            for t in c.rescueDevices['destinations']:
                if source['parent']!=t['parent']:
                    c.rescueTarget.addItem(describe(t),t)
        update()
    def update():
        valid=bool(c.rescueTarget.currentData())
        c.rescueStart.setEnabled(valid)
        c.rescueResume.setEnabled(valid)
        c.instructions('GNU DDRESCUE   /   READ-ONLY SOURCE\nImage an idle disk to a separate unmounted ext4 partition. The first pass skips scraping. Resume uses the saved map and one retry pass.\n\n'+
                       ('DESTINATION\nA private rescue folder will hold image.raw, rescue.map and the final checksum.'
                        if valid else 'NO ELIGIBLE PAIR\nUse separate disks with serial numbers. Unmount all partitions on both disks and rescan. The boot USB is excluded.'))
    c.rescueSource.currentIndexChanged.connect(targets)
    c.rescueTarget.currentIndexChanged.connect(update)
    c.setTargets=targets
    c.rescueList()


def describe(device):
    return '    /    '.join([device['name'],device['model'],size(device['size'])])


def devices(c,data):
    c.rescueDevices=data
    c.rescueSource.clear()
    for entry in data['sources']:
        c.rescueSource.addItem(describe(entry),entry)
    c.setTargets()


def review(c,resume):
    src,dst=c.rescueSource.currentData(),c.rescueTarget.currentData()
    if not src or not dst or c.busy:return
    box=Sheet(c,'Resume image' if resume else 'Review disk image')
    box.text('READ    '+describe(src),leaf)
    box.text('WRITE   '+describe(dst),cream)
    box.text('Only use a trusted destination. The image includes private data. '
             'Keep the image, map and source record together. Never resume after modifying the source or image.')
    box.text('Resume revisits damaged regions and may stress a failing drive.' if resume else
             'The destination needs room for the entire source plus 64 MiB. Existing jobs are preserved.','#ffb667')
    box.actions('RESUME' if resume else 'START IMAGING','play')
    ok=box.exec()
    box.deleteLater()
    if not ok:return
    c.busyState(True)
    c.notify('')
    c.rescuePanel=Progress(src['size'],c.pauseRescue)
    c.present(c.rescuePanel)
    c.rescuePanel.pause.setFocus()
    c.runRescue(dict(source=src,target=dst,resume=resume))


class Progress(QWidget):
    def __init__(self,total,pause):
        super().__init__()
        box=QVBoxLayout(self)
        box.setContentsMargins(0,0,0,0)
        box.setSpacing(5)
        head=QHBoxLayout()
        self.status=caption('',15,cream)
        head.addWidget(self.status,1)
        def stop():
            self.pause.setEnabled(False)
            self.status.setText('SAVING MAP')
            pause()
        self.pause=Key('PAUSE',stop,'history',mini=True)
        self.pause.setFixedWidth(125)
        head.addWidget(self.pause)
        box.addLayout(head)
        self.surface=Surface()
        box.addWidget(self.surface,1)
        self.legend=caption('',12,mint)
        self.legend.setWordWrap(True)
        box.addWidget(self.legend)
        self.path=caption('',12,leaf)
        self.path.setWordWrap(True)
        box.addWidget(self.path)
        self.render(dict(phase='OPENING',**blank(total)))

    def render(self,event):
        counts=event['counts']
        percent=100*event.get('checked',counts.get('+',0))/event['total']
        self.status.setText(f"{event['phase']}   /   {percent:.2f}%")
        self.surface.grid=event['grid']
        self.surface.update()
        self.legend.setText('    '.join(name+' '+size(counts.get(code,0)) for code,name in STATES.items()
                                      if counts.get(code) or code in '+?-'))
        self.path.setText(event.get('folder',''))


def finish(c,error=''):
    phase=c.rescuePanel.status.text().split()[0]
    c.journal.add('rescue-image','Failed' if error else {'COMPLETE':'Completed','PAUSED':'Paused'}.get(phase,'Incomplete'))
    c.rescuePanel.pause.hide()
    c.busyState(False)
    if error:
        c.rescuePanel.status.setText('STOPPED')
        c.rescuePanel.path.setText(error)
    c.rescueStart.setFocus()
