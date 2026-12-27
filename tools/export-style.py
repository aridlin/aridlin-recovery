"""Compare or export Recovery's shared components to a Dither Press checkout."""
import argparse
from pathlib import Path
import shutil

parser = argparse.ArgumentParser(description=__doc__)
parser.add_argument('checkout', type=Path, help='Root of the aridlin/dither-press clone')
parser.add_argument('--check', action='store_true', help='Report differences without writing')
args = parser.parse_args()
repo = Path(__file__).resolve().parents[1]
folder = args.checkout.resolve() / 'dither-press'
if not (folder / 'gallery.py').is_file():
    parser.error('Expected a Dither Press checkout containing dither-press/gallery.py')

sources = [repo / 'live' / name for name in (
    'instruments.py', 'pressdialog.py', 'pressmenu.py', 'platters.py', 'volumes.py',
    'press.lua', 'checkview.py', 'statusviews.py', 'results.py', 'fields.py', 'dumbass.py',
)]
sources += [repo / 'desktop/titlebar.py', repo / 'dither-press/Press.cs']
pairs = [(src, folder / src.name) for src in sources]
pairs += [(src, folder / 'art' / src.name) for src in sorted((repo / 'art').iterdir())
          if src.is_file() and src.suffix in ('.ttf', '.txt', '.png', '.svg')]
pairs += [(repo / 'overlay/home/live/.config/ghostty' / name, folder / 'ghostty' / name)
          for name in ('config.ghostty', 'press-warp.glsl')]
for src, dest in pairs:
    if args.check:
        if not dest.is_file() or dest.read_bytes() != src.read_bytes():
            raise SystemExit(f'Shared component differs: {dest}')
    else:
        dest.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(src, dest)
