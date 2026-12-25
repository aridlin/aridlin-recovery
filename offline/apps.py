"""Portable x64 deployments. No installer execution, autoruns or hive edits."""
from contextlib import ExitStack
import hashlib
import io
import json
import os
from pathlib import Path
import stat
import tempfile
import zipfile

from appcatalog import APPS
from . import inspection, write_session

MEDIA = Path('/run/arid/disc/Offline')
FOLDER = 'Aridlin Apps'


def selection(request, item):
    names=request.get('apps')
    if not item.get('uuid') or request.get('uuid')!=item['uuid']:
        raise ValueError('Windows volume changed. Rescan and review again.')
    if not isinstance(names,list) or not names or not all(isinstance(n,str) for n in names):
        raise ValueError('Select portable apps.')
    chosen=[app for app in APPS if app.url and app.name in names]
    if len(chosen)!=len(names):
        raise ValueError('Unknown, duplicate or setup-only app.')
    return chosen


def package(app):
    # Work from one bounded snapshot. USB removal or replacement cannot change
    # bytes between the SHA-256 check and extraction.
    path=MEDIA/app.archive
    if not path.is_file() or path.stat().st_size>128*1024**2:
        raise ValueError('Missing or oversized USB archive.')
    data=path.read_bytes()
    if hashlib.sha256(data).hexdigest()!=app.sha256:
        raise ValueError('USB package failed SHA-256 verification.')
    return zipfile.ZipFile(io.BytesIO(data))


def members(app, archive):
    entries={}
    names=set()
    for entry in archive.infolist():
        name=entry.filename
        if not name.startswith(app.prefix):
            raise ValueError('Unexpected archive layout.')
        name=name[len(app.prefix):].rstrip('/')
        if not name and entry.is_dir():
            continue
        if (any(part in ('','.','..') or part.endswith((' ','.')) for part in name.split('/'))
                or ':' in name or '\\' in name or name.casefold() in names
                or stat.S_ISLNK(entry.external_attr>>16)):
            raise ValueError('Unsafe archive entry.')
        names.add(name.casefold())
        if not entry.is_dir():
            entries[name]=entry
    if app.exe not in entries or sum(e.file_size for e in entries.values())!=app.size:
        raise ValueError('Unexpected app executable or size.')
    return entries


def available(root, packages):
    kernel=root/'Windows/System32/kernel32.dll'
    if kernel.resolve()!=kernel or not kernel.is_file():
        raise ValueError('No matching Windows installation.')
    with kernel.open('rb') as f:
        header=f.read(64)
        if len(header)!=64 or header[:2]!=b'MZ':
            raise ValueError('Missing Windows executable header.')
        f.seek(int.from_bytes(header[60:64],'little'))
        if f.read(6)!=b'PE\0\0\x64\x86':
            raise ValueError('These packages require x64 Windows.')
    folder=root/FOLDER
    # NTFS-3G exposes case-sensitive names. Windows normally folds them.
    matches=[p for p in root.iterdir() if p.name.casefold()==FOLDER.casefold()]
    if matches and (matches!=[folder] or folder.resolve()!=folder or not folder.is_dir()):
        raise ValueError('Conflicting or redirected Aridlin Apps folder.')
    existing={p.name.casefold() for p in folder.iterdir()} if matches else set()
    stats=os.statvfs(root)
    unit=stats.f_frsize or stats.f_bsize
    free=stats.f_bavail*unit
    sizes={}
    for app,entries in packages.items():
        if app.name.casefold() in existing:
            raise ValueError(f'{app.name} already exists. Existing files are never replaced.')
        dirs={p for name in entries for p in Path(name).parents}
        sizes[app.name]=sum((entry.file_size+unit-1)//unit*unit for entry in entries.values()) + unit*(len(dirs)+len(entries)+1)
    return dict(sizes=sizes,required=sum(sizes.values()),free=free)


def deploy(root, app, archive, entries):
    parent=root/FOLDER
    parent.mkdir(exist_ok=True)
    target=parent/app.name
    # Publish only a complete directory. On failure clean just our staging tree.
    with tempfile.TemporaryDirectory(dir=parent,prefix='.arid-') as name:
        stage=Path(name)
        for path,entry in entries.items():
            dest=stage/path
            dest.parent.mkdir(parents=True,exist_ok=True)
            data=archive.read(entry)
            with dest.open('xb') as f:
                f.write(data)
                f.flush()
                os.fsync(f.fileno())
            if dest.read_bytes()!=data:
                raise ValueError('Readback verification failed.')
        if os.path.lexists(target):
            raise ValueError('Destination already exists.')
        stage.rename(target)


def dispatch(action,item,stream,run):
    raw=stream.read(4097)
    if len(raw)>4096:
        raise ValueError('Oversized app request.')
    request=json.loads(raw)
    if not isinstance(request,dict):
        raise ValueError('Invalid app request.')
    chosen=selection(request,item)
    with ExitStack() as stack:
        packages={}
        archives={}
        for app in chosen:
            print(f'{app.name}   /   Checking USB package',flush=True)
            try:
                archives[app]=stack.enter_context(package(app))
                packages[app]=members(app,archives[app])
            except (OSError,ValueError,zipfile.BadZipFile) as exc:
                raise ValueError(f'{app.name} failed: {exc}. No files written.') from exc
        run('ntfs-3g.probe','--readwrite',item['path'])
        def validate(root):
            if inspection.sleep_state(root)!='No hibernation file found':
                raise ValueError('Fully shut down Windows with hibernation disabled.')
            plan=available(root,packages)
            if plan['required']!=request.get('required') or plan['free']<plan['required']:
                raise ValueError('Space requirements changed or insufficient free space. Review again.')
            return root
        if action=='apps-review':
            with inspection.inspect_volume(item,'apps-review',run) as root:
                if inspection.sleep_state(root)!='No hibernation file found':
                    raise ValueError('Fully shut down Windows with hibernation disabled.')
                plan=available(root,packages)
            print(json.dumps(plan))
            return
        if action!='apps-copy':
            raise ValueError('Invalid app action.')
        failures=[]
        with write_session.writable_windows(item,run,validate) as root:
            for index,app in enumerate(chosen,1):
                print(f'[{index}/{len(chosen)}] {app.name}   /   Copying and verifying',flush=True)
                try:
                    deploy(root,app,archives[app],packages[app])
                    print(f'{app.name}   /   Verified portable copy   /   {FOLDER}/{app.name}/{app.exe}',flush=True)
                except (ValueError,OSError,zipfile.BadZipFile) as exc:
                    failures.append(app.name)
                    print(f'{app.name}   /   FAILED   /   {exc}',flush=True)
        if failures:
            raise ValueError('Failed: '+', '.join(failures)+'. Other verified copies are retained.')
        print('Volume unmounted. To undo, remove only the new app folders.')
