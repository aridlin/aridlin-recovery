"""Portable Files updates. Stage a complete version before switching on next launch."""
import hashlib
import json
import os
from pathlib import Path
import re
import shutil
import stat
import subprocess
import sys
import tarfile
import tempfile
import threading
import time
import urllib.request
import zipfile

VERSION = '0.3.4'
ROOT = Path(__file__).resolve().parents[1]
REPO = 'aridlin/aridlin-recovery'
FEED = f'https://api.github.com/repos/{REPO}/releases?per_page=100'
WINDOWS = sys.platform=='win32'
RUNTIME = 'runtime/pythonw.exe' if WINDOWS else 'runtime/bin/python3.12'
ASSET = 'Aridlin-Files-'+('Windows-x64.zip' if WINDOWS else 'Linux-x86_64.tar.gz')
APP = 'Aridlin-Files'
MAX = 256*1024*1024
SEMVER = re.compile(r'[0-9]{1,6}\.[0-9]{1,6}\.[0-9]{1,6}')
lock = threading.Lock()


def version(s):
    return tuple(map(int,s.split('.'))) if SEMVER.fullmatch(s) else ()


def base(root):
    return root.parent.parent if root.parent.name=='.updates' and version(root.name) else root


def current(root):
    store = base(root)/'.updates'
    try:
        v = (store/'current').read_text('ascii').strip()
        dest = store/v
        if (version(v)>version(VERSION) and not store.is_symlink() and not dest.is_symlink()
                and (dest/RUNTIME).is_file() and (dest/'explorer/app.py').is_file()):
            return dest
    except (OSError,ValueError):
        pass


def redirect():
    if not (ROOT/RUNTIME).is_file():
        return
    target = current(ROOT)
    if target and target!=ROOT:
        args = [str(target/RUNTIME),'-I','-B',str(target/'explorer/app.py'),*sys.argv[1:]]
        try:
            if WINDOWS:
                subprocess.Popen(args)
                raise SystemExit(0)
            os.execv(args[0],args)
        except OSError:
            pass  # The original portable installation is still usable.


def select(releases, installed=VERSION, asset=ASSET):
    best = None
    for release in releases:
        tag = release.get('tag_name','')
        if release.get('draft') or release.get('prerelease') or not tag.startswith('files-v'):
            continue
        v = tag[7:]
        if version(v)<=version(best[0] if best else installed):
            continue
        url = f'https://github.com/{REPO}/releases/download/{tag}/{asset}'
        for a in release.get('assets',[]):
            digest = a.get('digest') or ''
            if (a.get('name')==asset and a.get('browser_download_url')==url and
                    re.fullmatch('sha256:[a-f0-9]{64}',digest) and 0<a.get('size',0)<=MAX):
                best = (v,url,digest[7:],a['size'])
    return best


def fetch(url):
    request = urllib.request.Request(url,headers={'User-Agent':'Aridlin-Files/'+VERSION})
    response = urllib.request.urlopen(request,timeout=25)
    if not response.url.startswith('https://'):
        response.close()
        raise ValueError('Update connection was not secure.')
    return response


def check(installed=VERSION):
    with fetch(FEED) as response:
        return select(json.loads(response.read(4*1024*1024)),installed)


def download(release,path):
    _,url,digest,size = release
    total = 0
    sha = hashlib.sha256()
    with fetch(url) as src, path.open('xb') as out:
        while chunk:=src.read(256*1024):
            total += len(chunk)
            if total>size:
                raise ValueError('Incorrect download size.')
            sha.update(chunk)
            out.write(chunk)
    if total!=size or sha.hexdigest()!=digest:
        raise ValueError('Update failed SHA-256 verification.')


def unpack(path,folder,windows=WINDOWS):
    # Accept only regular files in the portable distribution, never links or devices.
    total = 0
    with (zipfile.ZipFile(path) if windows else tarfile.open(path,'r:gz')) as archive:
        for i,entry in enumerate(archive.infolist() if windows else archive):
            if windows:
                name,size = entry.filename,entry.file_size
                mode = entry.external_attr>>16
                if entry.is_dir():
                    continue
                regular = stat.S_IFMT(mode) in (0,stat.S_IFREG)
            else:
                name,size,mode = entry.name,entry.size,entry.mode
                if entry.isdir():
                    continue
                regular = entry.isfile()
            parts = name.split('/')
            total += size
            if (not regular or i>30000 or total>4*MAX or len(parts)<2 or parts[0]!=APP or
                    any(p in ('','.','..') or p.endswith((' ','.')) or '\\' in p or ':' in p for p in parts)):
                raise ValueError('Invalid update archive.')
            dest = folder.joinpath(*parts[1:])
            dest.parent.mkdir(parents=True,exist_ok=True)
            with (archive.open(entry) if windows else archive.extractfile(entry)) as src, dest.open('xb') as out:
                shutil.copyfileobj(src,out)
            if not windows and mode & 0o111:
                dest.chmod(0o755)
    if not (folder/'explorer/app.py').is_file() or not (folder/RUNTIME).is_file():
        raise ValueError('Incomplete portable update.')


def stage(root,release):
    store = base(root)/'.updates'
    if store.is_symlink() or not version(release[0]):
        raise ValueError('Invalid update location.')
    store.mkdir(mode=0o700,exist_ok=True)
    dest = store/release[0]
    with tempfile.TemporaryDirectory(dir=store) as tmp:
        tmp = Path(tmp)
        download(release,tmp/'archive')
        unpack(tmp/'archive',tmp/'payload')
        if current(root)==dest:
            return
        (tmp/'payload').rename(dest)
        (tmp/'version').write_text(release[0],'ascii')
        (tmp/'version').replace(store/'current')


def start(window,manual=False):
    settings = window.settings
    if not manual:
        if not settings.value('autoUpdate',True,type=bool) or not (ROOT/RUNTIME).is_file():
            return
        if 0<=time.time()-settings.value('lastUpdate',0,type=int)<86400:
            return
    if not lock.acquire(False):
        if manual:
            window.note('Already checking for updates.')
        return
    if manual:
        window.note('Checking for Files updates…')
    settings.setValue('lastUpdate',int(time.time()))

    def worker():
        try:
            pending = current(ROOT)
            update = check(pending.name if pending else VERSION)
            if update and (ROOT/RUNTIME).is_file():
                stage(ROOT,update)
                message = f'Files {update[0]} ready. Reopen Files to update.'
            elif update:
                message = f'Files {update[0]} available. Source checkouts require a manual update.'
            elif pending:
                message = f'Files {pending.name} ready. Reopen Files to update.'
            else:
                message = f'Files {VERSION} is up to date.' if manual else ''
        except Exception as exc:
            message = 'Update failed. '+str(exc) if manual else ''
        finally:
            lock.release()
        if message:
            try:
                window.updateMessage.emit(message)
            except RuntimeError:
                pass
    threading.Thread(target=worker,daemon=True).start()
