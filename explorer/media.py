"""Small, bounded preview jobs. No opening files in their associated app."""
from collections import OrderedDict
from hashlib import sha256
from pathlib import Path
import os
import shutil
import struct
import subprocess
import tempfile
import zipfile
import xml.etree.ElementTree as ET

from PyQt6.QtCore import QObject, QRunnable, QSize, QStandardPaths, QThreadPool, Qt, pyqtSignal
from PyQt6.QtGui import QImage, QImageReader

MOVIE=set('mp4 mkv mov webm avi m4v mpg mpeg 3gp flv wmv mts ts'.split())
IMAGE=set('png jpg jpeg webp gif bmp tiff tif avif heic heif ico jxl'.split())
OFFICE=set('docx xlsx pptx odt ods odp'.split())
TEXT=set('txt md csv tsv log ini cfg conf json xml html css js tsx py c h cpp rs java kt lua yaml yml sh toml sql bat ps1'.split())
ARCHIVE={'zip','jar','apk','epub'}
EXE={'exe','dll'}
FFMPEG=shutil.which('ffmpeg')
WINDOWS_THUMB=Path(__file__).with_name('thumbnail.exe')
LIMIT=128*1024*1024


def kind(path):
    return path.suffix[1:].lower()


def fit(image,size):
    if image.isNull() or max(image.width(),image.height())<=size:
        return image
    return image.scaled(size,size,Qt.AspectRatioMode.KeepAspectRatio,Qt.TransformationMode.SmoothTransformation)


def output(args,timeout=6):
    try:
        proc=subprocess.run(args,stdin=subprocess.DEVNULL,stdout=subprocess.PIPE,stderr=subprocess.DEVNULL,
            timeout=timeout,creationflags=getattr(subprocess,'CREATE_NO_WINDOW',0))
        return proc.stdout if not proc.returncode else b''
    except (OSError,subprocess.TimeoutExpired):
        return b''


def video_args(path):
    return [FFMPEG,'-nostdin','-v','error','-threads','2','-protocol_whitelist','file,pipe',
            '-i',str(path),'-an','-sn','-dn','-threads','1','-filter_threads','1']


def poster(path,size):
    if not FFMPEG:
        return QImage()
    args=video_args(path)+['-frames:v','1','-vf',f'scale={size}:{size}:force_original_aspect_ratio=decrease',
        '-f','image2pipe','-c:v','png','pipe:1']
    if kind(path) in MOVIE:
        for seek in ('2','0.3'):
            attempt=args.copy()
            i=attempt.index('-i')
            attempt[i:i]=['-ss',seek]
            image=QImage.fromData(output(attempt))
            if not image.isNull():
                return image
    return QImage.fromData(output(args))


def office(path):
    with zipfile.ZipFile(path) as z:
        def part(name):
            if name in z.NameToInfo and z.getinfo(name).file_size<=3*1024*1024:
                return z.read(name)
            return b''
        picture=part('Thumbnails/thumbnail.png') or part('docProps/thumbnail.jpeg')
        names=['word/document.xml','content.xml','xl/sharedStrings.xml','xl/worksheets/sheet1.xml']
        names.extend(f'ppt/slides/slide{i}.xml' for i in range(1,9))
        lines=[]
        for name in names:
            data=part(name)
            if not data or b'<!DOCTYPE' in data.upper():
                continue
            root=ET.fromstring(data)
            for block in root.iter():
                if block.tag.rsplit('}',1)[-1] in ('p','si','row','h'):
                    text=' '.join(s.strip() for s in block.itertext() if s.strip())
                    if text:
                        lines.append(text)
                if len(lines)>220:
                    break
        return QImage.fromData(picture),'\n'.join(lines)[:32000]


def executable(path):
    # Read the icon resource only. Never invoke the selected executable.
    if not shutil.which('wrestool'):
        return QImage()
    ico=output(['wrestool','-x','-t','14',str(path)])
    if len(ico)>6 and ico[:4]==b'\0\0\1\0':
        for i in range(min(128,int.from_bytes(ico[4:6],'little'))):
            if 22+16*i>len(ico):
                break
            length,offset=struct.unpack_from('<II',ico,14+16*i)
            if ico[offset:offset+4]==b'\x89PNG':
                return QImage.fromData(ico[offset:offset+length])
        img=QImage.fromData(ico)
        if img.isNull() and FFMPEG:
            # FFmpeg's ICO demuxer needs seekable input.
            with tempfile.TemporaryDirectory() as tmp:
                icon=Path(tmp)/'resource.ico'
                icon.write_bytes(ico)
                img=poster(icon,256)
        return img
    return QImage()


def decode(path,size):
    ext=kind(path)
    if path.is_symlink() or not path.is_file():
        return QImage(),'No preview for this item'
    if ext in OFFICE:
        return office(path)
    if ext in ARCHIVE:
        with zipfile.ZipFile(path) as z:
            return QImage(),'\n'.join(z.namelist()[:300])[:32000]
    if ext in TEXT or not ext:
        with path.open('rb') as f:
            data=f.read(65536)
        if data.startswith((b'\xff\xfe',b'\xfe\xff')):
            return QImage(),data.decode('utf-16',errors='replace')
        if b'\x00' not in data:
            return QImage(),data.decode('utf-8-sig',errors='replace') or 'Empty file'
    img=QImage()
    if ext in IMAGE:
        reader=QImageReader(str(path))
        reader.setAutoTransform(True)
        source=reader.size()
        if source.isValid() and max(source.width(),source.height())>size:
            reader.setScaledSize(source.scaled(QSize(size,size),Qt.AspectRatioMode.KeepAspectRatio))
        img=reader.read()
    if img.isNull() and ext=='pdf' and shutil.which('pdftoppm'):
        img=QImage.fromData(output(['pdftoppm','-singlefile','-scale-to',str(size),'-png',str(path)]))
    if img.isNull() and os.name=='nt' and WINDOWS_THUMB.exists():
        img=QImage.fromData(output([str(WINDOWS_THUMB),str(path),str(size)]))
    if img.isNull() and ext in EXE:
        img=executable(path)
    if img.isNull() and ext in MOVIE|IMAGE:
        img=poster(path,size)
    return fit(img,size),''


class Channel(QObject):
    finished=pyqtSignal(object,QImage,str)


class Render(QRunnable):
    def __init__(self,key,channel,cache):
        super().__init__()
        self.key,self.channel,self.cache=key,channel,cache

    def run(self):
        path,stamp,length,size=self.key
        img,text=QImage(),''
        try:
            disk=None
            if size<=512 and self.cache and kind(path) in MOVIE|IMAGE|EXE|{'pdf'}:
                disk=self.cache/(sha256(os.fsencode(str(self.key))).hexdigest()+'.png')
                if disk.is_file():
                    img=QImage(str(disk))
                    if not img.isNull():
                        os.utime(disk,None)
            if img.isNull():
                img,text=decode(path,size)
                img=fit(img,size)
                if disk and not img.isNull():
                    try:
                        disk.parent.mkdir(mode=0o700,parents=True,exist_ok=True)
                        with tempfile.NamedTemporaryFile(dir=disk.parent,delete=False) as tmp:
                            tmp_path=Path(tmp.name)
                        try:
                            if img.save(str(tmp_path),'PNG'):
                                os.replace(tmp_path,disk)
                        finally:
                            tmp_path.unlink(missing_ok=True)
                    except OSError:
                        pass
        except Exception:
            text='Preview unavailable'
        self.channel.finished.emit(self.key,img,text)


class Prune(QRunnable):
    def __init__(self,folder):
        super().__init__()
        self.folder=folder

    def run(self):
        try:
            entries=[(f.stat().st_mtime_ns,f.stat().st_size,f) for f in self.folder.glob('*.png')]
            total=0
            for _,length,path in sorted(entries,reverse=True):
                total+=length
                if total>LIMIT:
                    path.unlink(missing_ok=True)
        except OSError:
            pass


class Thumbnails(QObject):
    ready=pyqtSignal(object)
    instance=None

    @classmethod
    def shared(cls):
        if cls.instance is None:
            cls.instance=cls()
        return cls.instance

    def __init__(self):
        super().__init__()
        self.jobs=QThreadPool(self)
        self.jobs.setMaxThreadCount(4)
        self.channel=Channel()
        self.channel.finished.connect(self.finished)
        self.memory=OrderedDict()
        self.used=self.count=0
        self.running=set()
        self.pending=OrderedDict()
        root=os.getenv('ARIDLIN_FILES_CACHE') or QStandardPaths.writableLocation(QStandardPaths.StandardLocation.CacheLocation)
        self.folder=Path(root)/'thumbnails-v1' if root else None

    def request(self,key):
        if key in self.memory:
            self.memory.move_to_end(key)
            return self.memory[key]
        if key not in self.running:
            self.pending[key]=None
            self.pending.move_to_end(key)
            while len(self.pending)>24:
                self.pending.popitem(last=False)
            self.pump()
        return None

    def pump(self):
        while self.pending and len(self.running)<4:
            key,_=self.pending.popitem()
            self.running.add(key)
            self.jobs.start(Render(key,self.channel,self.folder))

    def finished(self,key,img,text):
        self.running.discard(key)
        self.memory[key]=(img,text)
        self.used+=img.sizeInBytes()+len(text)*4
        while self.used>96*1024*1024 or len(self.memory)>360:
            _,(old,s)=self.memory.popitem(last=False)
            self.used-=old.sizeInBytes()+len(s)*4
        if self.folder and self.count%32==0:
            self.jobs.start(Prune(self.folder))
        self.count+=1
        self.ready.emit(key)
        self.pump()
