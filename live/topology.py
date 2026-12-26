"""Read-only partition inventory. Offsets from lsblk START are in 512-byte sectors."""
from PyQt6.QtWidgets import QWidget,QVBoxLayout,QHBoxLayout,QComboBox
from PyQt6.QtGui import QPainter,QColor
from PyQt6.QtCore import Qt,pyqtSignal
from accountview import caption
from diagnosis import size,Finding
from healthview import Cards
from instruments import Key,leaf,mint,cream,dark,line,font,bg
from dumbass import tile,RISING,DOTS,VERTICAL

EFI_TYPES={'c12a7328-f81f-11d2-ba4b-00a0c93ec93b','0xef'}


def describe(node):
    fs=node.get('fstype') or ''
    role={'crypto_luks':'LUKS','bitlocker':'BitLocker','lvm2_member':'LVM member',
          'linux_raid_member':'RAID member'}.get(fs.lower(),fs or 'No filesystem reported')
    if str(node.get('parttype')).lower() in EFI_TYPES:
        role='EFI system partition   /   '+role
    bits=[role,size(node['size'])]
    if node.get('start') is not None:
        bits.append('Start '+str(node['start']))
    if node.get('ro'):
        bits.append('Read only')
    return '   ·   '.join(bits)


def layers(node,depth=0):
    yield depth,node
    for part in node.get('children',[]):
        yield from layers(part,depth+1)


def ranges(disk,width):
    # Reserve a clickable width for small partitions. Distribute the rest
    # according to actual sizes and leave gaps for unallocated space.
    segments=[]
    for index,(depth,part) in enumerate(layers(disk)):
        if depth!=1 or part.get('start') is None or not disk['size']:
            continue
        start=int(part['start'])*512
        end=start+part['size']
        if 0<=start<end<=disk['size']:
            segments.append((start,end,index))
    pad=min(56,width//(len(segments)*2)) if segments else 0
    scale=width-pad*len(segments)
    for count,(start,end,index) in enumerate(sorted(segments)):
        left=start*scale//disk['size']+count*pad
        right=end*scale//disk['size']+(count+1)*pad
        yield index,left,max(1,right-left)


class Diagram(QWidget):
    selected=pyqtSignal(int)

    def __init__(self):
        super().__init__()
        self.setFixedHeight(64)
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        self.disk=None
        self.current=0

    def highlight(self,index):
        self.current=index
        self.update()

    def mousePressEvent(self,event):
        x=event.position().x()
        if self.disk:
            for index,start,width in ranges(self.disk,self.width()):
                if start<=x<start+width:
                    self.selected.emit(index)
                    return
            self.selected.emit(0)

    def paintEvent(self,event):
        p=QPainter(self)
        p.fillRect(self.rect(),QColor(dark))
        if not self.disk:return
        entries=list(layers(self.disk))
        p.setFont(font(14,True))
        for index,x,w in ranges(self.disk,self.width()):
            active=self.current==index
            tint=leaf if active else line
            p.fillRect(x,1,w,60,QColor(tint))
            p.setOpacity(.48)
            p.drawTiledPixmap(x,1,w,60,tile((RISING,DOTS,VERTICAL)[index%3],4,bg if active else leaf))
            p.setOpacity(1)
            p.fillRect(x,0,1,63,QColor(cream))
            if w>38:
                node=entries[index][1]
                name=node['name'] if w>=110 else ('EFI' if str(node.get('parttype')).lower() in EFI_TYPES else f'{index:02}')
                p.setPen(QColor(bg if active else cream))
                p.drawText(x+10,0,w-16,60,Qt.AlignmentFlag.AlignVCenter,
                           p.fontMetrics().elidedText(name,Qt.TextElideMode.ElideRight,w-17))


class Topology(QWidget):
    def __init__(self,disks):
        super().__init__()
        box=QVBoxLayout(self)
        box.setContentsMargins(0,0,0,0)
        self.diagram=Diagram()
        self.rows=Cards()
        self.rows.currentRowChanged.connect(self.diagram.highlight)
        self.diagram.selected.connect(self.rows.setCurrentRow)
        self.diagram.selected.connect(lambda _:self.rows.setFocus())
        box.addWidget(self.diagram)
        box.addWidget(self.rows,1)
        self.disks=disks

    def select(self,index):
        if index<0:return
        disk=self.disks[index]
        self.diagram.disk=disk
        self.rows.populate(Finding('Storage','   '.join(['›']*depth+[part['name'],part['type'].upper()]),
                                   describe(part)) for depth,part in layers(disk))
        self.rows.setCurrentRow(0)
        self.rows.scrollToTop()
        self.diagram.update()


def page(c):
    box=c.page('Partition map')
    row=QHBoxLayout()
    c.diskPicker=QComboBox()
    c.diskPicker.setAccessibleName('Physical disk')
    c.diskPicker.setSizeAdjustPolicy(QComboBox.SizeAdjustPolicy.AdjustToMinimumContentsLengthWithIcon)
    row.addWidget(c.diskPicker,1)
    row.addWidget(Key('RESCAN',c.partitionMap,'reload',mini=True))
    box.addLayout(row)
    box.addWidget(caption('READ ONLY    /    Start in sectors    /    Small partitions enlarged',12,mint))
    c.partitionMap()


def show(c,disks):
    import json
    disks=[d for d in disks if d['type']=='disk' and not d['name'].startswith('zram')]
    c.diskPicker.clear()
    c.notify(json.dumps(disks,indent=2))
    if not disks:return c.notify('No physical disks reported.')
    view=Topology(disks)
    for d in disks:
        c.diskPicker.addItem('    /    '.join(filter(None,[d['name'],d.get('model'),size(d['size'])])))
    c.diskPicker.currentIndexChanged.connect(view.select)
    view.select(0)
    c.present(view)
