"""Offline Windows and firmware observations. Never change boot configuration."""
import os
from pathlib import Path
import re
import struct
import subprocess as sp
import tempfile

GLOBAL='8be4df61-93ca-11d2-aa0d-00e098032b8c'
ESP='c12a7328-f81f-11d2-ba4b-00a0c93ec93b'


def row(title,detail,state='INFO'):
    return dict(group='Boot',title=title,detail=detail,state=state)


def variable(path):
    try:
        with path.open('rb') as stream:
            return stream.read(65536)[4:]  # efivarfs prepends variable attributes
    except OSError:
        return b''


def firmware(path=Path('/sys/firmware/efi/efivars')):
    order=variable(path/('BootOrder-'+GLOBAL))
    if not order or len(order)%2:
        yield row('UEFI boot order','Unavailable in this session. Check firmware settings or boot the USB in UEFI mode.','UNKNOWN')
        return
    for index,(num,) in enumerate(struct.iter_unpack('<H',order[:512]),1):
        key=f'Boot{num:04X}'
        data=variable(path/(key+'-'+GLOBAL))
        title=f'{index:02}   /   {key}'
        if len(data)<8:
            yield row(title,'Entry unreadable or missing','UNKNOWN')
            continue
        flags,length=struct.unpack_from('<IH',data)
        end=next((i for i in range(6,len(data)-1,2) if data[i:i+2]==b'\0\0'),None)
        if end is None or end+2+length>len(data):
            yield row(title,'Malformed boot entry','REVIEW')
            continue
        label=data[6:end].decode('utf-16-le','replace')
        label=''.join(c for c in label if c.isprintable())[:100]
        yield row(title,('Active' if flags&1 else 'Inactive')+'   /   '+(label or 'Unnamed entry'))


def exists(root,name,magic=None):
    item=root
    for part in name.split('/'):
        item=item/part
        if item.is_symlink():return False
    if magic is None:return item.is_dir()
    if not item.is_file():return False
    with item.open('rb') as f:
        return f.read(len(magic))==magic


def inspect(root,device,fs):
    if fs=='ntfs':
        if not exists(root,'Windows/System32'):
            yield row(device,'No Windows/System32 directory detected.')
            return
        yield row('Windows   /   '+device,'Windows/System32 found. Inspect the loader and firmware entries below.')
        checks=[('Windows/System32/winload.efi',b'MZ'),('Windows/System32/winload.exe',b'MZ'),
                ('Windows/System32/ntoskrnl.exe',b'MZ')]
    else:
        if not exists(root,'EFI/Microsoft'):
            yield row(device+'   /   EFI','No Microsoft directory on this EFI partition. Check the other disks.')
            return
        checks=[('EFI/Microsoft/Boot/bootmgfw.efi',b'MZ'),('EFI/Microsoft/Boot/BCD',b'regf')]
    for name,magic in checks:
        valid=exists(root,name,magic)
        yield row(device+'   /   '+name,'Expected file header present' if valid else
                  'Missing file or unexpected header. Review the selected boot mode before repair.',
                  'INFO' if valid else 'REVIEW')


def inspect_device(dev,fs,run):
    directory=tempfile.mkdtemp(dir='/run')
    try:
        options='ro,nodev,nosuid,noexec,umask=077'
        if fs=='ntfs':options+=',norecover'
        run('mount','-t','ntfs-3g' if fs=='ntfs' else 'vfat','-o',options,dev,directory,timeout=12)
        try:
            if not os.path.ismount(directory) or not os.statvfs(directory).f_flag & os.ST_RDONLY:
                raise ValueError('Cannot confirm read-only mount.')
            return list(inspect(Path(directory),dev,fs))
        finally:
            run('umount',directory,timeout=10)
    finally:
        if not os.path.ismount(directory):
            os.rmdir(directory)


def scan(boot,volume,run):
    import json
    os.unshare(os.CLONE_NEWNS)
    run('mount','--make-rprivate','/')
    records=json.loads(run('lsblk','-Jlp','-o','PATH,TYPE,FSTYPE,PARTTYPE,PKNAME,MOUNTPOINTS',
                           timeout=8))['blockdevices']
    findings=[]
    for record in records:
        dev=record['path']
        if dev==boot or record['pkname']==boot or record['type'] not in ('disk','part'):
            continue
        fs=(record['fstype'] or '').lower()
        if fs in ('bitlocker','crypto_luks'):
            findings.append(row(dev,'Encrypted volume. Contents were not inspected.','UNKNOWN'))
            continue
        if fs!='ntfs' and not (fs=='vfat' and str(record['parttype']).lower() in (ESP,'0xef')):
            continue
        if any(record.get('mountpoints') or []):
            findings.append(row(dev,'Already mounted. Unmount before inspection.','UNKNOWN'))
            continue
        try:
            if volume(dev)['fstype']!=fs:
                raise ValueError('Filesystem changed')
            findings.extend(inspect_device(dev,fs,run))
        except (OSError,ValueError,sp.SubprocessError):
            findings.append(row(dev,'Read-only inspection unavailable. Check volume state and rescan.','UNKNOWN'))
    if not findings:
        findings.append(row('Windows volumes','No NTFS or EFI candidates detected.','UNKNOWN'))
    findings.extend(firmware())
    return findings
