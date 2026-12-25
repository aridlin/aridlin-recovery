"""Linux writer. The GUI opens the ISO as the desktop user, inherited on stdin.

This worker is self-contained and imports only the isolated Python stdlib.
It accepts no paths for the source, checksum, devices or output files.
"""
import fcntl
import hashlib
import os
from pathlib import Path
import re
import stat
import struct
import sys

CHUNK = 4 << 20
SYS = Path('/sys/class/block')


def require(ok, message):
    if not ok:
        raise ValueError(message)


def layout(source):
    meta = os.fstat(source.fileno())
    require(stat.S_ISREG(meta.st_mode) and meta.st_size % 512 == 0,
            'Select the original, uncompressed recovery ISO.')
    source.seek(0)
    mbr = source.read(512)
    require(mbr[510:] == b'\x55\xaa' and mbr[446] == 128 and any(mbr[:440])
            and source.read(8) != b'EFI PART', 'Missing hybrid boot record.')
    parts = [struct.unpack_from('<B3xB3xII', mbr, 446 + i*16) for i in range(4)]
    require([p[1] for p in parts] == [0x83,0xef,0x0c,0x0c]
            and all(p[0] == 0 for p in parts[1:]), 'Unexpected partition layout.')
    end = 68
    for i in (1,0,2,3):
        _,_,start,length = parts[i]
        require(start >= end and length > 0, 'Invalid partition boundaries.')
        end = start + length
    require(end*512 == meta.st_size, 'Truncated or extended recovery image.')
    source.seek(32768)
    pvd = source.read(512)
    require(pvd[:7] == b'\x01CD001\x01' and pvd[40:72].strip() == b'ARIDREC',
            'Missing ARIDREC system volume.')
    for i,label in ((1,b'EFI'),(2,b'ARIDTOOLS'),(3,b'ARIDLOG')):
        _,_,start,length = parts[i]
        source.seek(start*512)
        fat = source.read(512)
        require(fat[510:] == b'\x55\xaa' and fat[11:13] == b'\0\x02',
                'Invalid boot sector on '+label.decode())
        if i == 1:
            require(fat[54:57] == b'FAT' or fat[82:85] == b'FAT','Invalid EFI volume.')
        else:
            require(fat[71:82].strip() == label and fat[82:90].strip() == b'FAT32'
                    and struct.unpack_from('<II',fat,28) == (start,length),
                    'Invalid data volume '+label.decode())
    return meta.st_size


def stream(source, size, progress, target=None):
    source.seek(0)
    digest = hashlib.sha256()
    remaining = size
    while remaining:
        block = source.read(min(remaining,CHUNK))
        require(block, 'Unexpected end of image or device.')
        if target is not None:
            require(target.write(block) == len(block), 'Incomplete USB write.')
        digest.update(block)
        remaining -= len(block)
        progress(1-remaining/size)
    return digest.hexdigest()


def inspect_image(source, expected, progress):
    size = layout(source)
    digest = stream(source,size,progress)
    require(not expected or expected == digest, 'Image SHA-256 mismatch. Choose a fresh ISO.')
    return size,digest


def identity(name, size, source_dev):
    require(re.fullmatch('sd[a-z]+',name), 'Select a whole USB disk.')
    node = SYS / name
    def read(field):
        return (node/field).read_text().strip()
    require(any(re.fullmatch('usb[0-9]+',part) for part in node.resolve(strict=True).parts)
            and read('removable') == '1' and read('device/type') == '0'
            and not (node/'partition').exists(), 'Only removable USB disks are supported.')
    require(read('ro') == '0', 'The USB disk is read only.')
    require(read('queue/logical_block_size') == '512', 'A 512-byte logical sector size is required.')
    capacity = int(read('size'))*512
    require(capacity >= size and capacity > 0, 'Insufficient USB capacity.')
    nodes = [node, *node.glob(name+'[0-9]*')]
    devices = {(child/'dev').read_text().strip() for child in nodes}
    require(f'{os.major(source_dev)}:{os.minor(source_dev)}' not in devices,
            'The ISO is on the selected disk.')
    require(not any(any((child/'holders').iterdir()) for child in nodes), 'USB disk is busy.')
    mounts = Path('/proc/self/mountinfo').read_text(errors='replace').splitlines()
    names = {child.name for child in nodes}
    require(not any(row.split()[2] in devices or
                    Path(row.split(' - ')[-1].split()[1]).name in names for row in mounts),
            'Unmount all USB partitions first.')
    swaps = Path('/proc/swaps').read_text(errors='replace').splitlines()[1:]
    require(not any(Path(row.split()[0]).name in names for row in swaps),
            'USB disk contains active swap.')
    if os.geteuid() == 0:
        # Exclusive block opens cover active filesystems. Also refuse other
        # processes holding raw descriptors, e.g. another imaging utility.
        for task in Path('/proc').glob('[0-9]*'):
            if task.name == str(os.getpid()):
                continue
            try:
                for fd in (task/'fd').iterdir():
                    try:
                        path = os.readlink(fd)
                    except FileNotFoundError:
                        continue
                    if path.startswith('/dev/') and Path(path).name in names:
                        raise ValueError('Another process is using the USB disk.')
            except (FileNotFoundError, ProcessLookupError):
                continue
    return read('dev'),int(read('diskseq')),capacity,read('device/model')


def write_verified(source, target, size, expected, report):
    target.seek(0)
    written = stream(source,size,lambda f:report('Writing',f),target)
    target.flush()
    os.fsync(target.fileno())
    require(written == expected, 'ISO changed while writing. Do not boot this USB.')
    os.posix_fadvise(target.fileno(),0,size,os.POSIX_FADV_DONTNEED)
    actual = stream(target,size,lambda f:report('Verifying',f))
    require(actual == expected, 'USB verification failed. Do not boot this USB.')


def main(source, name, sequence, checksum):
    require(os.geteuid() == 0 and os.getenv('PKEXEC_UID'), 'Start the writer from the desktop.')
    require(re.fullmatch('[a-f0-9]{64}',checksum), 'Missing image checksum.')
    def report(stage,f):
        print(stage,int(f*100),flush=True)
    size,_ = inspect_image(source,checksum,lambda f:report('Checking',f))
    srcdev = os.fstat(source.fileno()).st_dev
    token = identity(name,size,srcdev)
    devid,seq,capacity,_ = token
    require(str(seq)==sequence, 'The USB disk changed. Refresh and select it again.')
    fd = os.open('/dev/'+name,os.O_RDWR|os.O_EXCL|os.O_NOFOLLOW)
    with os.fdopen(fd,'r+b',buffering=0) as disk:
        statinfo = os.fstat(fd)
        require(stat.S_ISBLK(statinfo.st_mode)
                and f'{os.major(statinfo.st_rdev)}:{os.minor(statinfo.st_rdev)}' == devid,
                'Invalid target device.')
        def ioctl64(code):
            return struct.unpack('=Q',fcntl.ioctl(fd,code,bytes(8)))[0]
        # Linux BLKGETDISKSEQ and BLKGETSIZE64.
        require(ioctl64(0x80081280) == seq and ioctl64(0x80081272) == capacity
                and token == identity(name,size,srcdev), 'The USB device changed.')
        write_verified(source,disk,size,checksum,report)


if __name__ == '__main__':
    try:
        main(sys.stdin.buffer,*sys.argv[1:])
    except Exception as exc:
        sys.exit(str(exc))
