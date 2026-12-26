"""Host measurements only. No live-USB helper or preview dependencies."""
import ctypes
import hashlib
import json
import os
from pathlib import Path
import re
import subprocess
import sys
import time

import probes

WINDOWS=sys.platform=='win32'
SYSTEM=Path(os.environ.get('SystemRoot',r'C:\Windows'))/'System32'
CHECKS={'ext2':('e2fsck','-fn'),'ext3':('e2fsck','-fn'),'ext4':('e2fsck','-fn'),
        'ntfs':('ntfsfix','-n'),'vfat':('fsck.fat','-n'),'exfat':('fsck.exfat','-n'),
        'btrfs':('btrfs','check','--readonly'),'xfs':('xfs_repair','-n')}


def stats():
    if WINDOWS:
        class Memory(ctypes.Structure):
            _fields_=[('length',ctypes.c_uint32),('load',ctypes.c_uint32),
                      ('total',ctypes.c_uint64),('available',ctypes.c_uint64),
                      ('rest',ctypes.c_uint64*5)]
        mem=Memory()
        mem.length=ctypes.sizeof(mem)
        ctypes.windll.kernel32.GetTickCount64.restype=ctypes.c_uint64
        if not ctypes.windll.kernel32.GlobalMemoryStatusEx(ctypes.byref(mem)):
            raise OSError('Memory counters unavailable')
        return mem.total,mem.available,ctypes.windll.kernel32.GetTickCount64()//1000
    values=dict(re.findall(r'^(MemTotal|MemAvailable):\s+(\d+)',probes.read(Path('/proc/meminfo')),re.M))
    return (int(values['MemTotal'])*1024,int(values['MemAvailable'])*1024,
            int(float(Path('/proc/uptime').read_text().split()[0])))


def windows_scan():
    script=Path(__file__).with_name('collect.ps1').read_text()
    proc=subprocess.run([SYSTEM/'WindowsPowerShell/v1.0/powershell.exe','-NoProfile','-NonInteractive',
                         '-Command',script],capture_output=True,timeout=70,creationflags=subprocess.CREATE_NO_WINDOW)
    if proc.returncode:
        raise OSError('Windows storage inventory failed. Check PowerShell and the Storage service.')
    data=json.loads(proc.stdout.decode('utf-8-sig'))
    if not data['memory'].get('MemTotal') or data['memory'].get('MemAvailable') is None:
        data['memory']={}
    return data


def inventory():
    if WINDOWS:return windows_scan()
    data=probes.collect()
    available=probes.records('lsblk','-Jb','-e','7,11','-o','NAME,TYPE,FSTYPE,MOUNTPOINTS,UUID,SIZE,FSAVAIL')
    def enrich(disk,source):
        disk.update(mounted=any(source.get('mountpoints') or []),uuid=source.get('uuid'),free=source.get('fsavail'))
        if source.get('fstype'):disk['fstype']=source['fstype']
        children={n['name']:n for n in source.get('children',[])}
        for part in disk.get('children',[]):
            if part['name'] in children:enrich(part,children[part['name']])
    sources={d['name']:d for d in available}
    for disk in data['disks']:
        if disk['name'] in sources:enrich(disk,sources[disk['name']])
    return data


def selections(data):
    for disk in data['disks']:
        if disk['type']!='disk' or disk['name'].startswith('zram'):continue
        yield disk,disk
        for part in disk.get('children',[]):
            if part['type']=='part':yield disk,part


def filesystem_command(part,windows=WINDOWS):
    fs=(part.get('fstype') or '').lower()
    if windows:
        volume=part.get('volume') or ''
        if not re.fullmatch('[A-Za-z]:',volume) or fs not in ('ntfs','fat','fat32','exfat'):
            raise ValueError('Choose an NTFS, FAT or exFAT partition with a drive letter.')
        return [str(SYSTEM/'chkdsk.exe'),volume]
    name=part['name']
    if not re.fullmatch(r'(?:[svh]d[a-z]+\d*|nvme\d+n\d+(?:p\d+)?|mmcblk\d+(?:p\d+)?)',name) or fs not in CHECKS:
        raise ValueError('Choose an unmounted supported filesystem.')
    if part.get('mounted',True) or part.get('children'):
        raise ValueError('The volume is mounted or in use. Unmount it first or boot the recovery USB.')
    tool,*args=CHECKS[fs]
    return ['/usr/bin/pkexec','/usr/bin/'+tool,*args,'/dev/'+name]


def check(part):
    command=filesystem_command(part)
    if WINDOWS:
        if not ctypes.windll.shell32.IsUserAnAdmin():
            raise ValueError('For CHKDSK, close the app and choose Run as administrator on Aridlin.exe.')
    else:
        if not Path(command[1]).is_file():
            raise OSError('Install '+Path(command[1]).name+' to check this filesystem.')
        current=probes.records('lsblk','-Jb','-o','NAME,TYPE,SIZE,FSTYPE,UUID,MOUNTPOINTS',command[-1])
        if (len(current)!=1 or any(current[0].get('mountpoints') or []) or current[0].get('children')
                or any(current[0].get(k)!=part.get(k) for k in ('name','type','size','uuid','fstype'))):
            raise ValueError('Drive changed or is in use. Rescan before checking.')
    proc=subprocess.run(command,stdout=subprocess.PIPE,stderr=subprocess.STDOUT,stdin=subprocess.DEVNULL,
                        creationflags=subprocess.CREATE_NO_WINDOW if WINDOWS else 0,timeout=3600)
    return proc.returncode,proc.stdout.decode('oem' if WINDOWS else 'utf8',errors='replace')


def checksum(path,progress):
    h=hashlib.sha256()
    with Path(path).open('rb') as f:
        start=os.fstat(f.fileno())
        last=0
        while chunk:=f.read(2**20):
            h.update(chunk)
            if time.monotonic()-last>.1:
                progress(f.tell()/max(1,start.st_size))
                last=time.monotonic()
        end=os.fstat(f.fileno())
        if (end.st_mtime_ns,end.st_size)!=(start.st_mtime_ns,start.st_size) or f.tell()!=end.st_size:
            raise OSError('The file changed while it was being read.')
    return h.hexdigest()
