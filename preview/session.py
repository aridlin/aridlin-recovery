"""One session shared by the console, Files, the editor and terminal."""
from pathlib import PurePosixPath as Path
from posixpath import normpath
from time import strftime
from bootfiles import TARGETS

DRIVES = [
    dict(path='/dev/nvme0n1p3',label='Windows',fstype='ntfs',size='476G',uuid='0E96-4B11',dirty=False),
    dict(path='/dev/sda1',label='Studio',fstype='ntfs',size='932G',uuid='418D-70C3',dirty=True),
    dict(path='/dev/sdb1',label='Archive',fstype='ext4',size='2.0T'),
    dict(path='/dev/mmcblk0p1',label='Camera',fstype='exfat',size='64G'),
]
VOLUMES = {
    'Windows':('win','NTFS',476,148),
    'Studio':('winusb','NTFS',932,521),
    'Archive':('disk','EXT4',2048,1254),
    'Camera':('sd','EXFAT',64,35),
    'ARIDTOOLS':('usb','FAT32',.2,.03),
    'ARIDLOG':('usb','FAT32',.25,.21),
}
ROOT=Path('/')

class Session:
    def __init__(self):
        # Directories use None. Even the programs are just text in this tree.
        self.nodes={ROOT:None}
        for name in VOLUMES:self.put(ROOT/name)
        for drive in ('Windows','Studio'):
            for target in TARGETS:self.put(ROOT/drive/target,'Windows 11   /   '+target+'\nBuild 26100.4652')
            for name in ('Program Files','ProgramData','Users/Morgan/AppData/Local','Users/Morgan/Downloads','Users/Shared'):
                self.put(ROOT/drive/name)
            self.put(ROOT/drive/'Users/Morgan/Documents/notes.txt','Before the restart\n\nCheck USB input and the display driver.\nCopy the project folder to Archive.\n')
            self.put(ROOT/drive/'Windows/INF/setupapi.dev.log','10:24    HID keyboard device     installed\n10:27    Display adapter         updated\n')
            self.put(ROOT/drive/'Users/Morgan/Desktop/Project/scene.ini','[display]\nwidth=1920\nheight=1080\n')
        self.put('/Archive/Recovered')
        self.put('/Archive/Reference/System32')
        self.put('/Archive/Images/Studio.img','Studio    /    NTFS    /    932 GiB')
        self.put('/Archive/README.txt','Keep the originals until you verify your copies.\n')
        self.put('/Camera/DCIM/100MEDIA/INDEX.TXT','Session 04    /    18 frames')
        self.put('/ARIDTOOLS/Recovery.exe','Aridlin Recovery for Windows\nDrive checks, Windows Recovery and service status.')
        self.put('/ARIDTOOLS/Install.exe','Offline installers\n7-Zip, Firefox, VLC, Notepad++, SumatraPDF, Everything')
        self.put('/ARIDTOOLS/HID.bat','Input and display recovery\n1  Device installation history\n2  Driver packages\n3  Safe Mode\n4  System Restore')
        self.put('/ARIDLOG/START.txt','Reports from Drive check are stored here.\n')
        self.put('/ARIDLOG/NEXT.txt','Studio   /   NTFS\nDirty bit set. Check the volume in Windows.\n')
        self.accounts={
            'Windows':[('000003E9','Morgan','enabled',True),('000003EA','Workshop','disabled',False),
                       ('000003EB','Alex','enabled',False),('000003EC','Studio','enabled; locked',True)],
            'Studio':[('000003F2','Edit suite','enabled',False),('000003F3','Production','enabled',True)]}
        self.backups={key:[] for key in self.accounts}
        self.audit=[]
        self.record('Drive check','Studio')
        self.wifi='Studio 5G'
        self.ethernet=True

    def record(self,operation,volume):
        self.audit.append(dict(timestamp=strftime('%H:%M:%S'),operation=operation,volume_id=volume,outcome='succeeded'))

    def put(self,path,value=None):
        path=Path(path)
        for parent in reversed(path.parents):self.nodes.setdefault(parent,None)
        self.nodes[path]=value

    def resolve(self,cwd,name):
        return Path(normpath('/'+str(cwd/name).lstrip('/')))

    def children(self,path):
        return sorted((p for p in self.nodes if p!=path and p.parent==path),
                      key=lambda p:(self.nodes[p] is not None,p.name.casefold()))

    def transfer(self,pairs,move):
        # Validate the whole group before applying it, including nested folders.
        updates={}
        for src,dst in pairs:
            if src not in self.nodes or dst in self.nodes or dst in updates:
                raise ValueError('Missing source or existing destination. Choose another name.')
            if src.parent==ROOT and move or src in dst.parents or dst.parent==ROOT:
                raise ValueError('Choose a folder on another volume or outside the source.')
            for p,value in self.nodes.items():
                if p==src or src in p.parents:updates[dst/p.relative_to(src)]=value
        if move:self.remove([src for src,_ in pairs])
        self.nodes.update(updates)

    def remove(self,paths):
        if any(p.parent==ROOT for p in paths):raise ValueError('Volume roots are fixed.')
        for p in list(self.nodes):
            if any(p==src or src in p.parents for src in paths):del self.nodes[p]
