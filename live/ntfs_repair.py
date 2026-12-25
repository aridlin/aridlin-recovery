"""One-file NTFS boot repair. No writable mount is exported to the desktop."""
from contextlib import contextmanager
import fcntl
import hashlib
import json
import os
from pathlib import Path
import re
import stat
import subprocess
import tempfile

TARGETS = (
    'Windows/System32/winload.efi',
    'Windows/System32/winload.exe',
    'Windows/System32/ntoskrnl.exe',
    'Windows/System32/drivers/stornvme.sys',
    'Windows/System32/drivers/storahci.sys',
    'Windows/System32/drivers/disk.sys',
    'Windows/System32/drivers/volmgr.sys',
    'Windows/System32/drivers/Ntfs.sys',
    'Windows/Boot/EFI/bootmgfw.efi',
    'Windows/Boot/Fonts/seguiemj.ttf',
    'Windows/Boot/Fonts/wgl4_boot.ttf',
)
LIMIT = 64 * 1024 * 1024
BASE = 'nosuid,nodev,noexec,umask=077'
HIBER = 'Hibernation or Fast Startup marker detected'


def digest(path):
    with path.open('rb') as stream:
        return hashlib.file_digest(stream,'sha256').hexdigest()


def validate_source(name,data):
    if name not in TARGETS or len(data)>LIMIT or len(data)<256:
        raise ValueError('Choose a matching Windows boot file up to 64 MiB.')
    if name.endswith('.ttf'):
        if data[:4] not in (b'\0\1\0\0',b'true',b'OTTO'):
            raise ValueError('Expected a TrueType or OpenType font.')
        return
    offset = int.from_bytes(data[60:64],'little')
    if (data[:2]!=b'MZ' or offset < 64 or data[offset:offset+6]!=b'PE\0\0\x64\x86'
            or data[offset+24:offset+26]!=b'\x0b\x02'):
        raise ValueError('Expected a 64-bit x86 Windows image.')
    # This is a format check. Trust and build compatibility come from the source.
    if Path(name).stem.lower().encode('utf-16le') not in data.lower():
        raise ValueError('The replacement lacks the expected component name.')


def target(root,name):
    if name not in TARGETS:
        raise ValueError('Unsupported repair target.')
    path = root/name
    if path.resolve()!=path or not stat.S_ISREG(path.lstat().st_mode):
        raise ValueError('The existing file must be a regular file without links in its path.')
    if path.stat().st_size>LIMIT:
        raise ValueError('Target exceeds the 64 MiB repair limit.')
    if os.path.lexists(str(path)+'.bak'):
        raise ValueError('A .bak already exists. Preserve it elsewhere before trying again.')
    return path


@contextmanager
def mounted(device,run,options='ro,norecover'):
    folder = Path(tempfile.mkdtemp(prefix='arid-boot-',dir='/run'))
    try:
        run('mount','-t','ntfs-3g','-o',options+','+BASE,device,str(folder))
        try:
            readonly = bool(os.statvfs(folder).f_flag & os.ST_RDONLY)
            if not folder.is_mount() or readonly != options.startswith('ro,'):
                raise ValueError('NTFS did not grant the requested mount mode. Repair stopped.')
            yield folder
        finally:
            run('umount',str(folder))
    finally:
        if not folder.is_mount():
            folder.rmdir()


def status(item,run):
    dev = item['path']
    info = run('ntfsinfo','-m','-f',dev)
    flags = re.search(r'^\s*Volume Flags:\s*(0x[\da-fA-F]+)',info,re.M)
    if not flags:
        raise ValueError('Cannot read NTFS flags.')
    probe = subprocess.run(['ntfs-3g.probe','--readwrite',dev],capture_output=True).returncode
    if probe not in (0,14,15):
        raise ValueError(f'NTFS mount probe failed ({probe}). Use Windows repair tools.')
    return dict(uuid=item['uuid'],path=dev,dirty=bool(int(flags[1],16)&1),
                unclean=probe==15,discard=probe==14)


def inspect(item,name,run):
    from offline.inspection import sleep_state
    state = status(item,run)
    with mounted(item['path'],run) as root:
        path = target(root,name)
        sleep = sleep_state(root)
        state.update(name=name,old=digest(path),size=path.stat().st_size,
                     available=os.statvfs(root).f_bavail*os.statvfs(root).f_frsize,
                     sleep=sleep,discard=state['discard'] or sleep==HIBER)
        return state


def options(review,consent):
    flags = ['rw']
    if review['dirty'] or review.get('unclean'):
        if consent.get('recover') is not True:
            raise ValueError('NTFS journal recovery was not confirmed.')
        flags.append('recover')
    else:
        flags.append('norecover')
    if review['discard']:
        if consent.get('discard') is not True:
            raise ValueError('Discarding the saved session was not confirmed.')
        flags.append('remove_hiberfile')
    return ','.join(flags)


def repair(item,review,request,data,run):
    from fileops import Replacement
    name = review['name']
    validate_source(name,data)
    checksum = hashlib.sha256(data).hexdigest()
    if checksum!=request.get('new') or request.get('review')!=review:
        raise ValueError('The file or volume changed. Inspect it again.')
    if checksum==review['old']:
        raise ValueError('Files already match. No change needed.')
    if review['available']<review['size']+len(data)+1048576:
        raise ValueError('Insufficient space for the staged file and backup.')
    mode = options(review,request)
    with tempfile.TemporaryDirectory(dir='/run') as temp:
        source = Path(temp)/'replacement'
        source.write_bytes(data)
        if digest(source)!=checksum:
            raise OSError('Could not verify the staged replacement.')
        with mounted(item['path'],run,mode) as root:
            path = target(root,name)
            if digest(path)!=review['old']:
                raise ValueError('The original changed during mount. No file was replaced.')
            Replacement(source,path).apply()
            os.sync()
    with mounted(item['path'],run) as root:
        if digest(root/name)!=checksum or digest(root/(name+'.bak'))!=review['old']:
            raise OSError('Post-write verification failed. Check the original .bak before booting.')
    print('Replacement and .bak verified after remount. Volume unmounted.')
    print(name+'\nSHA-256   '+checksum)


def dispatch(action,dev,volume,run,stream):
    request = json.loads(stream.readline(8192))
    if not isinstance(request,dict) or request.get('name') not in TARGETS:
        raise ValueError('Choose a supported Windows boot file.')
    with open('/run/arid-account-write.lock','a') as lock:
        fcntl.flock(lock,fcntl.LOCK_EX | fcntl.LOCK_NB)
        item = volume(dev)
        if item['fstype']!='ntfs' or not item.get('uuid'):
            raise ValueError('Select an unlocked NTFS partition with a volume ID.')
        review = inspect(item,request['name'],run)
        if action=='ntfs-inspect':
            print(json.dumps(review))
        elif action=='ntfs-repair':
            repair(item,review,request,stream.read(LIMIT+1),run)
