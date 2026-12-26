"""Live Places list. Inventory is read only. Mounting is an explicit user action."""
import json
from pathlib import Path
import shutil
import sys
from PyQt6.QtCore import QObject,QProcess,QStorageInfo,QTimer,Qt
from PyQt6.QtWidgets import QApplication,QScrollArea,QSizePolicy,QVBoxLayout,QWidget
from instruments import leaf,font
from components import label
from navigation import artwork,symbol,destination
from fileview import icon
from pressmenu import PressMenu

WIN=sys.platform=='win32'
INVENTORY="""[Console]::OutputEncoding=[Text.Encoding]::UTF8
Get-Partition | Where-Object { !$_.IsHidden -and !$_.IsSystem -and !$_.DriveLetter -and !$_.IsOffline -and
    !($_.AccessPaths -match '^[A-Za-z]:') } | ForEach-Object {
    $v=$_ | Get-Volume -ErrorAction SilentlyContinue
    if($v.FileSystem -in 'NTFS','FAT32','exFAT','ReFS') {
        [pscustomobject]@{disk=$_.DiskNumber;part=$_.PartitionNumber;id=$_.UniqueId;label=$v.FileSystemLabel;fs=$v.FileSystem}
    }
} | ConvertTo-Json -Compress"""


def linux_devices(data):
    def flatten(devices):
        for d in devices:
            if d.get('children'):
                yield from flatten(d['children'])
            elif (d.get('type') in ('part','disk','lvm','crypt','raid1','raid0','md','rom')
                  and d.get('fstype') in ('ntfs','ntfs3','ext2','ext3','ext4','exfat','vfat','xfs',
                                         'btrfs','iso9660','udf','f2fs','hfsplus','jfs')
                  and d.get('path','').startswith('/dev/')):
                yield d
    for d in flatten(data.get('blockdevices',[])):
        name=d.get('label') or Path(d['path']).name
        mounts=[m for m in d.get('mountpoints',[]) if m and m.startswith('/')]
        if not mounts:
            yield 'Mount '+name,d['path'],None
        for path in mounts:
            if path not in ('/','/.snapshots','/root','/srv','/home') and not path.startswith(('/boot','/var/','/etc/','/usr/','/.snapshots/')):
                yield Path(path).name or name,d['path'],Path(path)


class FavoriteArea(QScrollArea):
    def __init__(self,places):
        super().__init__()
        self.places=places
        self.setWidgetResizable(True)
        self.setAcceptDrops(True)
        self.setStyleSheet('QScrollArea{background:transparent;border:0;}QWidget#places{background:transparent;}')
        self.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)

    def dragEnterEvent(self,event):
        if destination(event.mimeData()):
            event.setDropAction(Qt.DropAction.CopyAction);event.accept()

    dragMoveEvent=dragEnterEvent

    def dropEvent(self,event):
        folder=destination(event.mimeData())
        if folder:
            event.setDropAction(Qt.DropAction.CopyAction);event.accept()
            self.places.pin(folder,True)


class Places(QObject):
    def __init__(self,owner,button,locations):
        super().__init__(owner)
        QApplication.instance().aboutToQuit.connect(self.stop)
        self.owner,self.button=owner,button
        self.base=list(locations())
        self.volumes=[]
        self.device=None
        self.area=FavoriteArea(self)
        self.area.setToolTip('Drop folders here to add favorites')
        owner.sidebar.body.addWidget(self.area)
        add=button('','plus',owner.pin)
        add.setSizePolicy(QSizePolicy.Policy.Fixed,QSizePolicy.Policy.Fixed)
        add.setFixedWidth(36)
        add.setAccessibleName('Toggle favorite')
        add.setToolTip('Add or remove current favorite   Ctrl+D')
        owner.sidebar.heading.addWidget(add)
        self.poll=QTimer(owner)
        self.poll.timeout.connect(self.scan)
        self.poll.start(12000 if WIN else 5000)
        self.reader=QProcess(owner)
        self.reader.finished.connect(self.read)
        self.reader.errorOccurred.connect(lambda _:self.update([]))
        self.mount=QProcess(owner)
        self.mount.finished.connect(self.mounted)
        self.mount.errorOccurred.connect(lambda _:owner.note(self.mount.errorString()))
        self.build()
        self.scan()

    def stop(self):
        if not self.poll.isActive():return
        self.poll.stop()
        for proc in (self.reader,self.mount):
            proc.blockSignals(True)
            if proc.state()!=QProcess.ProcessState.NotRunning:
                proc.kill()
                proc.waitForFinished(700)

    def pin(self,path,only_add=False):
        pins=self.owner.pins()
        value=str(path)
        if value in pins:
            if only_add:return
            pins.remove(value)
            self.owner.note('Removed favorite    '+value)
        else:
            pins.insert(0,value)
            self.owner.note('Favorite    '+value)
        self.owner.settings.setValue('pins',pins)
        for w in self.owner.windows:w.places.build()

    def scan(self):
        if self.reader.state()!=QProcess.ProcessState.NotRunning:return
        if WIN:
            self.reader.start('powershell.exe',['-NoProfile','-NonInteractive','-Command',INVENTORY])
        else:
            self.reader.start('lsblk',['--json','--output','PATH,TYPE,FSTYPE,LABEL,MOUNTPOINTS'])

    def read(self,code,*args):
        raw=bytes(self.reader.readAllStandardOutput())
        self.reader.readAllStandardError()
        try:
            data=json.loads(raw or b'[]')
            if WIN:
                rows=[('Mount '+(d['label'] or f"Disk {d['disk']}.{d['part']}"),
                       (int(d['disk']),int(d['part']),str(d['id'])),None)
                      for d in (data if isinstance(data,list) else [data]) if d.get('id')]
            else:rows=list(linux_devices(data)) if not code else []
        except (ValueError,TypeError,KeyError,AttributeError):rows=[]
        self.update(rows)

    def update(self,rows):
        known={p for _,_,p in rows if p}
        for v in QStorageInfo.mountedVolumes():
            path=Path(v.rootPath())
            if (v.isReady() and path not in known and
                (WIN or str(path).startswith(('/media/','/mnt/','/run/media/')))):
                rows.append((v.displayName() or str(path),None,path))
                known.add(path)
        rows.sort(key=lambda r:(r[2] is None,r[0].lower()))
        if rows!=self.volumes:
            self.volumes=rows
            self.build()
        if self.device and self.mount.state()==QProcess.ProcessState.NotRunning:
            target=next((p for _,d,p in rows if d==self.device and p),None)
            self.device=None
            if target:self.owner.active.go(target)

    def attach(self,device):
        if self.mount.state()!=QProcess.ProcessState.NotRunning:return
        if WIN:
            disk,part,uid=device
            # Recheck the stable ID after elevation, before assigning a free letter.
            import base64
            script=f"""$p=Get-Partition -DiskNumber {disk} -PartitionNumber {part} -ErrorAction Stop
if ($p.UniqueId -ne '{uid.replace("'","''")}' -or $p.DriveLetter -or $p.IsSystem -or $p.IsHidden) {{exit 1}}
$p | Add-PartitionAccessPath -AssignDriveLetter -ErrorAction Stop"""
            encoded=base64.b64encode(script.encode('utf-16le')).decode('ascii')
            self.mount.start('powershell.exe',['-NoProfile','-NonInteractive','-Command',
                f"$p=Start-Process powershell.exe -ArgumentList '-NoProfile -NonInteractive -EncodedCommand {encoded}' -Verb RunAs -PassThru -Wait -ErrorAction Stop; exit $p.ExitCode"])
        else:
            if not shutil.which('udisksctl'):
                self.owner.note('Install udisks2 to mount drives.');return
            self.device=device
            self.mount.start('udisksctl',['mount','--block-device',device])
        self.owner.note('Requesting mount    '+str(device))

    def mounted(self,code,*args):
        error=bytes(self.mount.readAllStandardError()).decode(errors='replace').strip()
        self.mount.readAllStandardOutput()
        if code:
            self.device=None
            self.owner.note(error or 'Mount cancelled or unavailable.')
        else:self.owner.note('Drive mounted')
        self.scan()

    def groups(self):
        yield 'FAVORITES',[(Path(x).name or x,'folder',Path(x),None) for x in self.owner.pins()]
        yield 'FOLDERS',[(title,kind,path,None) for title,kind,path in self.base[:4]]
        yield 'DRIVES',[(title,'disk' if path else 'plus',path,dev) for title,dev,path in self.volumes]
        yield 'MORE',[(title,kind,path,None) for title,kind,path in self.base[4:]]

    def action(self,path,device):
        return (lambda:self.owner.active.go(path)) if path else (lambda:self.attach(device))

    def build(self):
        old=self.area.verticalScrollBar().value()
        content=QWidget()
        content.setObjectName('places')
        box=QVBoxLayout(content);box.setContentsMargins(0,0,3,0);box.setSpacing(5)
        for group,rows in self.groups():
            if not rows:continue
            box.addWidget(label(group,11,leaf))
            for title,kind,path,dev in rows:
                name=font_metrics().elidedText(title.upper(),Qt.TextElideMode.ElideMiddle,112)
                key=self.button(name,kind,self.action(path,dev))
                key.setToolTip(title+'    /    '+str(path or dev))
                if group=='FAVORITES':
                    key.setContextMenuPolicy(Qt.ContextMenuPolicy.CustomContextMenu)
                    key.customContextMenuRequested.connect(lambda _,p=path:self.remove(p))
                box.addWidget(key)
            box.addSpacing(6)
        box.addStretch()
        previous=self.area.takeWidget()
        if previous:previous.deleteLater()
        self.area.setWidget(content)
        self.area.verticalScrollBar().setValue(old)

    def remove(self,path):
        menu=PressMenu(self.owner,'FAVORITE')
        menu.addAction(icon('close'),'Remove favorite',lambda:self.pin(path))
        self.owner.popup(menu)

    def menu(self):
        menu=PressMenu(self.owner,'PLACES')
        menu.addAction(icon('plus'),'Toggle favorite    Ctrl+D',self.owner.pin)
        for group,rows in self.groups():
            if rows:menu.addSeparator()
            for title,kind,path,dev in rows:
                art=artwork(symbol(path)) if path and kind=='folder' else icon(kind)
                name=str(path) if group=='FAVORITES' else title
                menu.addAction(art,name.replace('&','&&'),self.action(path,dev))
        self.owner.popup(menu)


def font_metrics():
    from PyQt6.QtGui import QFontMetrics
    return QFontMetrics(font(12,True))
