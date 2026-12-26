"""Re-use only the runtime and license payloads of our trusted Desktop builds."""
import argparse
import os
import sys
from importlib.metadata import distribution
from pathlib import Path
import subprocess
import tarfile
import tempfile
import zipfile


def assemble(runtime_dir, out):
    root = Path(__file__).resolve().parents[1]
    out.mkdir(parents=True, exist_ok=True)
    name = 'Aridlin-Files'
    payload = [root/'explorer'/n for n in ('app.py','laptop.py','updates.py','embedded.py','embedded.lua','operations.py','shelf.py','commands.py','preview.py','media.py','directory.py','navigation.py','places.py','repository.py','folderart.py')]
    payload += [root/'live'/(n+'.py') for n in (
        'files','fileops','fileview','instruments','dumbass','platters','volumes','fields','pressdialog','pressmenu')]
    payload += [root/'live/press.lua',root/'dither-press/components.py',root/'desktop/titlebar.py']
    payload += [p for p in (root/'art').iterdir() if p.suffix in ('.png','.svg','.txt','.ttf')]
    files = {f'{name}/{p.relative_to(root).as_posix()}':p for p in payload}
    files[f'{name}/dither-press/titlebar.py'] = files.pop(f'{name}/desktop/titlebar.py')
    files[f'{name}/README.md'] = root/'explorer/README.md'
    msgpack = distribution('msgpack')
    for file in msgpack.files:
        if file.parts[0]=='msgpack' and file.suffix=='.py':
            files[f'{name}/explorer/{file}'] = file.locate()
        elif file.name=='COPYING':
            files[f'{name}/licenses/msgpack-COPYING'] = file.locate()
    if f'{name}/licenses/msgpack-COPYING' not in files:
        raise ValueError('Install msgpack with its license file')
    def runtime(path):
        return path.startswith(('Aridlin-Desktop/runtime/','Aridlin-Desktop/licenses/'))

    with tempfile.TemporaryDirectory(dir=out) as stage:
        sys.path.insert(0,str(root/'editor'))
        from stage import stage_one
        source = Path(os.getenv('ARID_EDITOR_PLUGINS',Path.home()/'.local/share/nvim/lazy'))
        for line in (root/'editor/plugins.lock').read_text().splitlines():
            if not line.startswith(('mini.ai ','mini.pairs ','flash.nvim ')):
                continue
            plugin, _, revision, license_file = line.split()
            dest = Path(stage)/plugin
            stage_one(source/plugin,dest,revision,license_file)
            for path in dest.rglob('*'):
                if path.is_file() and (path.name==license_file or path.suffix=='.lua'):
                    files[f'{name}/explorer/plugins/{plugin}/{path.relative_to(dest)}'] = path
        exe = Path(stage)/(name+'.exe')
        subprocess.run(['x86_64-w64-mingw32-gcc','-municode','-mwindows','-Os','-s',
                        str(root/'explorer/launcher.c'),'-o',str(exe)],check=True)
        helper = Path(stage)/'thumbnail.exe'
        subprocess.run(['x86_64-w64-mingw32-g++','-std=c++17','-Os','-municode','-static','-s',
                        str(root/'explorer/thumbnail.cpp'),'-o',str(helper),'-lgdi32','-lshell32',
                        '-lole32','-luuid'],check=True)
        with zipfile.ZipFile(runtime_dir/'Aridlin-Desktop-Windows-x64.zip') as src, \
                zipfile.ZipFile(out/(name+'-Windows-x64.zip'),'w',zipfile.ZIP_DEFLATED) as dst:
            for path in src.namelist():
                if runtime(path):
                    dst.writestr(path.replace('Aridlin-Desktop/',name+'/',1),src.read(path))
            for path, file in files.items():
                dst.write(file,path)
            dst.write(helper,name+'/explorer/thumbnail.exe')
            dst.write(exe,name+'/'+exe.name)
        with tarfile.open(runtime_dir/'Aridlin-Desktop-Linux-x86_64.tar.gz','r|gz') as src, \
                tarfile.open(out/(name+'-Linux-x86_64.tar.gz'),'w:gz') as dst:
            for member in src:
                if runtime(member.name):
                    data = src.extractfile(member) if member.isfile() else None
                    member.name = member.name.replace('Aridlin-Desktop/',name+'/',1)
                    # Otherwise PAX overrides the rewritten name for long Qt paths.
                    member.pax_headers.pop('path', None)
                    dst.addfile(member,data)
            for path,file in files.items():
                dst.add(file,path)
            dst.add(root/'explorer/Aridlin-Files',name+'/Aridlin-Files')
    with tarfile.open(out/(name+'-Linux-x86_64.tar.gz')) as archive:
        for member in archive:
            if not member.name.startswith(name+'/'):
                raise ValueError(f'Unexpected path in portable build: {member.name}')


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('runtime_dir',type=Path)
    parser.add_argument('out',type=Path)
    args = parser.parse_args()
    assemble(args.runtime_dir,args.out)
