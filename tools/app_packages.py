"""Bundle only pinned, unmodified vendor archives on the ISO filesystem."""
import hashlib
from pathlib import Path
import shutil
import sys
import tempfile
import zipfile

sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'live'))
from appcatalog import APPS


def stage(folder):
    folder.mkdir(exist_ok=True,parents=True)
    for app in APPS:
        if not app.url:
            continue
        target=folder/app.archive
        if not target.exists():
            import requests
            with tempfile.TemporaryDirectory(dir=folder) as directory:
                temp=Path(directory)/app.archive
                with requests.get(app.url,stream=True,timeout=(15,90)) as response:
                    response.raise_for_status()
                    if not response.url.startswith('https://'):
                        raise ValueError('Refusing insecure package redirect')
                    with temp.open('xb') as out:
                        shutil.copyfileobj(response.raw,out)
                verify(temp,app)
                temp.rename(target)
        verify(target,app)
        print(app.archive,'verified')


def verify(path,app):
    with path.open('rb') as src:
        if hashlib.file_digest(src,'sha256').hexdigest()!=app.sha256:
            raise ValueError(f'Package digest mismatch: {path}')
    with zipfile.ZipFile(path) as archive:
        if sum(info.file_size for info in archive.infolist())!=app.size:
            raise ValueError(f'Unexpected package size: {path}')
        archive.getinfo(app.prefix+app.exe)


if __name__=='__main__':
    stage(Path(sys.argv[1])/'iso/Offline')
