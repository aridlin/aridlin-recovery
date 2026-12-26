"""Image an idle physical disk to a private directory on another ext4 volume.

The helper accepts disk identities only. No UI-provided filesystem paths,
filenames or ddrescue options enter the privileged operation.
"""
import hashlib
import json
import os
from pathlib import Path
import re
import select
import signal
import stat
import subprocess as sp
import sys
import tempfile
import time

from rescuemap import surface, blank

MAP='rescue.map'
IMAGE='image.raw'
META='source.json'
LIMIT=32*1024*1024


def digest(value):
    return hashlib.sha256(json.dumps(value,sort_keys=True).encode()).hexdigest()


def choices(tree,boot):
    sources,destinations=[],[]
    for disk in tree:
        name=disk['name']
        if (disk['type']!='disk' or not re.fullmatch(r'(sd[a-z]+|vd[a-z]+|nvme\d+n\d+|mmcblk\d+)',name)
                or '/dev/'+name==boot or not disk['size'] or disk.get('rm') and not disk.get('model')):
            continue
        children=disk.get('children',[])
        busy=lambda p:any(p.get('mountpoints') or []) or p.get('type') not in ('part','disk')
        if busy(disk) or any(busy(p) or p.get('children') for p in children):
            continue
        ident=disk.get('wwn') or disk.get('serial')
        if not ident or not disk.get('disk-seq'):
            continue
        common=dict(parent=name,model=disk.get('model') or name,
                    attachment=str(disk['disk-seq']),sector=disk['log-sec'])
        identity=digest([ident,disk.get('model'),disk['size'],disk['log-sec']])
        sources.append(dict(common,name=name,size=disk['size'],dev=disk['maj:min'],identity=identity))
        for part in children:
            if (part['type']=='part' and part['fstype']=='ext4' and part.get('uuid')
                    and not part['ro'] and not disk['ro'] and re.fullmatch(name+r'p?\d+',part['name'])):
                destinations.append(dict(common,name=part['name'],size=part['size'],dev=part['maj:min'],
                                         identity=digest([identity,part['uuid']])))
    # USB bridges sometimes reuse the same serial for every attached disk.
    from collections import Counter
    duplicates=Counter(d['identity'] for d in sources)
    sources=[d for d in sources if duplicates[d['identity']]==1]
    destinations=[d for d in destinations if d['parent'] in {s['name'] for s in sources}]
    return dict(sources=sources,destinations=destinations)


def inventory(boot):
    fields='NAME,TYPE,SIZE,FSTYPE,MODEL,RO,RM,MAJ:MIN,DISK-SEQ,WWN,SERIAL,UUID,MOUNTPOINTS,LOG-SEC'
    tree=json.loads(sp.check_output(['lsblk','-Jb','-e','7,11','-o',fields],timeout=10))
    return choices(tree['blockdevices'],boot)


def validate(pair,current):
    source,target=pair['source'],pair['target']
    if source not in current['sources'] or target not in current['destinations']:
        raise ValueError('Device changed or in use. Rescan before imaging.')
    if source['parent']==target['parent'] or source['dev']==target['dev']:
        raise ValueError('Select a different physical destination disk.')
    return source,target


def check_node(path,dev):
    st=path.lstat()
    if not stat.S_ISBLK(st.st_mode) or f'{os.major(st.st_rdev)}:{os.minor(st.st_rdev)}'!=dev:
        raise ValueError('Device identity changed.')


def contents(folder):
    for path in folder.iterdir():
        st=path.lstat()
        if (path.name not in (MAP,MAP+'.bak',IMAGE,META,'image.sha256')
                or not stat.S_ISREG(st.st_mode) or st.st_nlink!=1 or st.st_uid!=os.geteuid()):
            raise ValueError('Unexpected file in rescue directory. Preserve the existing job.')


def snapshot(folder,size):
    path=folder/MAP
    if path.stat().st_size>LIMIT:
        raise ValueError('Map too large for the graphical viewer. Keep the files for manual recovery.')
    return surface(path.read_text(encoding='ascii'),size)


def prepare(folder,identity,total,resume):
    if resume:
        st=folder.lstat()
        if not stat.S_ISDIR(st.st_mode) or st.st_uid!=os.geteuid() or st.st_mode & 0o077:
            raise ValueError('Expected a private rescue directory.')
        contents(folder)
        if (folder/'image.sha256').exists():
            raise ValueError('This image is already complete.')
        if (folder/META).stat().st_size>4096 or json.loads((folder/META).read_text())!=identity:
            raise ValueError('Source or destination does not match the saved job.')
        progress=snapshot(folder,total)
        image=(folder/IMAGE).stat()
        if (folder/MAP).stat().st_mtime_ns < image.st_mtime_ns:
            raise ValueError('Image was changed after the last saved map. Review it manually.')
        if image.st_size>total or image.st_size<progress['counts'].get('+',0):
            raise ValueError('Image length is inconsistent with the saved map.')
        allocated=image.st_blocks*512
    else:
        if folder.is_symlink() or folder.exists():
            raise ValueError('Job exists. Choose Resume to keep the current image and map.')
        allocated=0
        progress=blank(total)
    space=os.statvfs(folder.parent)
    if space.f_bavail*space.f_frsize < total-allocated+64*1024**2:
        raise ValueError('Insufficient free space for the image and map.')
    if not resume:
        folder.mkdir(mode=0o700)
        with (folder/META).open('x') as out:
            json.dump(identity,out)
            out.flush()
            os.fsync(out.fileno())
    return progress


def image(source,folder,identity,total,sector,resume,emit,stop,*,pass_fds=(),tool='ddrescue'):
    progress=prepare(folder,identity,total,resume)
    emit(dict(phase='IMAGING',**progress))
    flags=['--check-input-size','--retry-passes=1'] if resume else ['--no-scrape']
    cmd=[tool,'--quiet','--mapfile-interval=2,5','--sector-size='+str(sector),
         *flags,'--',str(source),IMAGE,MAP]
    previous=None
    paused=False
    with sp.Popen(cmd,cwd=folder,pass_fds=pass_fds,stdin=sp.DEVNULL) as proc:
        try:
            while proc.poll() is None:
                if not paused and stop():
                    proc.send_signal(signal.SIGINT)
                    paused=True
                try:
                    modified=(folder/MAP).stat().st_mtime_ns
                    if modified!=previous:
                        progress=snapshot(folder,total)
                        previous=modified
                        emit(dict(phase='IMAGING',**progress))
                except (ValueError,OSError):
                    pass  # The map may be mid-update. A final full check is mandatory.
                time.sleep(.25)
        finally:
            if proc.poll() is None:
                proc.send_signal(signal.SIGINT)
                proc.wait()
    if not paused and proc.returncode:
        raise ValueError(f'ddrescue exited with code {proc.returncode}. Preserve the image and map.')
    contents(folder)
    progress=snapshot(folder,total)
    if paused or progress['counts'].get('+',0)!=total:
        emit(dict(phase='PAUSED' if paused else 'INCOMPLETE',**progress))
        return
    if (folder/IMAGE).stat().st_size!=total:
        raise ValueError('Unexpected final image length.')
    sha=hashlib.sha256()
    checked=0
    last=0
    with (folder/IMAGE).open('rb') as data:
        os.fsync(data.fileno())
        while block:=data.read(4*1024**2):
            if stop():
                emit(dict(phase='PAUSED',**progress))
                return
            sha.update(block)
            checked+=len(block)
            if time.monotonic()-last>.5:
                emit(dict(phase='HASHING',checked=checked,**progress))
                last=time.monotonic()
    with (folder/'image.sha256').open('x') as stream:
        stream.write(sha.hexdigest()+'  '+IMAGE+'\n')
        stream.flush()
        os.fsync(stream.fileno())
    emit(dict(phase='COMPLETE',sha256=sha.hexdigest(),**progress))


def dispatch(boot):
    request=json.loads(sys.stdin.buffer.readline(8192))
    if not isinstance(request,dict) or set(request)!={'source','target','resume'}:
        raise ValueError('Invalid imaging request.')
    source,target=validate(request,inventory(boot))
    src=Path('/dev')/source['name']
    dest=Path('/dev')/target['name']
    check_node(src,source['dev'])
    check_node(dest,target['dev'])
    identity={'source':source['identity'],'target':target['identity'],'size':source['size']}
    folder_name='Aridlin-Rescue-'+identity['source'][:12]
    def emit(event):
        print(json.dumps(dict(event,folder=folder_name)),flush=True)
    def stop():
        return bool(select.select([sys.stdin],[],[],0)[0])
    # Isolate mount propagation and do not accept paths from the client.
    os.unshare(os.CLONE_NEWNS)
    sp.run(['mount','--make-rprivate','/'],check=True)
    mountpoint=tempfile.mkdtemp(dir='/run')
    try:
        fd=os.open(src,os.O_RDONLY|os.O_EXCL|os.O_NOFOLLOW)
        try:
            validate(request,inventory(boot))
            if os.lseek(fd,0,os.SEEK_END)!=source['size']:
                raise ValueError('Source size changed.')
            os.lseek(fd,0,os.SEEK_SET)
            sp.run(['mount','-t','ext4','-o','nodev,nosuid,noexec',dest,mountpoint],check=True)
            try:
                folder=Path(mountpoint)/folder_name
                image(f'/proc/self/fd/{fd}',folder,identity,source['size'],source['sector'],
                      request.get('resume') is True,emit,stop,pass_fds=(fd,))
            finally:
                sp.run(['umount',mountpoint],check=True)
        finally:
            os.close(fd)
    finally:
        # Never recursively remove a mount point, even when unmount fails.
        os.rmdir(mountpoint)
