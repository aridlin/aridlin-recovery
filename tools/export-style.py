"""Synchronize the standalone PyQt6 component kit with the recovery desktop."""
from pathlib import Path
import shutil
import sys

repo = Path(__file__).resolve().parents[1]
folder = repo/'dither-press'
sources = [repo/'live'/name for name in (
    'instruments.py','pressdialog.py','pressmenu.py','platters.py','volumes.py',
    'press.lua','checkview.py','statusviews.py','results.py','fields.py','dumbass.py',
)]
sources.append(repo/'desktop'/'titlebar.py')
for src in sources + sorted((repo/'art').glob('*')):
    if not src.is_file() or src.suffix not in ('.py','.lua','.ttf','.txt','.png','.svg'):
        continue
    dest = (folder/'art' if src.parent.name=='art' else folder)/src.name
    if '--check' in sys.argv:
        if not dest.is_file() or dest.read_bytes()!=src.read_bytes():
            raise SystemExit(f'Stale component {dest.name}. Run python3 tools/export-style.py')
    else:
        dest.parent.mkdir(parents=True,exist_ok=True)
        shutil.copyfile(src,dest)

for name in ['config.ghostty','press-warp.glsl']:
    src = repo/'overlay/home/live/.config/ghostty'/name
    dest = folder/'ghostty'/name
    if '--check' in sys.argv:
        if not dest.is_file() or dest.read_bytes()!=src.read_bytes():
            raise SystemExit(f'Stale terminal asset {name}. Run python3 tools/export-style.py')
    else:
        dest.parent.mkdir(parents=True,exist_ok=True)
        shutil.copyfile(src,dest)
