"""Read-only estimates for the files created by transaction.apply."""
import os
import subprocess
from pathlib import Path
from . import backup


def contents(sam):
    files = {}
    for name in ('SAM', 'SAM.LOG1', 'SAM.LOG2'):
        path = sam.with_name(name)
        if name != 'SAM' and not (path.exists() or path.is_symlink()):
            continue
        size = backup._regular(path).st_size
        if size > 128 * 1024**2:
            raise ValueError(f'{name} exceeds the supported backup size.')
        files[name] = size
    return files


def estimate(files, parent):
    stats = os.statvfs(parent)
    unit = stats.f_frsize or stats.f_bsize
    def allocated(n):
        return ((n + unit - 1) // unit) * unit
    # Each original has a directory and manifest. Budget for the journal,
    # two audit entries and directory growth, rounded to allocation units.
    overhead = (2 * len(files) + 1) * unit + allocated(16384) + 2 * allocated(16384)
    required = sum(allocated(n) for n in files.values()) + overhead
    return dict(files=files, required=required, free=stats.f_bavail * unit,
                parent=str(parent), device=os.stat(parent).st_dev)


def review(item, selected, run):
    from . import inspection, write_session
    with inspection.inspect_volume(item, 'backup-space', run) as root:
        sam = root/'Windows/System32/config/SAM'
        if sam.resolve() != sam:
            raise ValueError('Windows configuration path contains a link.')
        files = contents(sam)
    if selected:
        parent = write_session.backup_location(selected, item['path'], run, private=True)
        return estimate(files, parent)
    # Never choose between drives or send private data to a plain FAT volume.
    media = Path('/run/media/live')
    choices = []
    for path in media.iterdir() if media.is_dir() else ():
        try:
            if not os.path.ismount(path):
                continue
            parent = write_session.backup_location(path, item['path'], run, private=True)
            source = run('findmnt','-n','-o','SOURCE','-T',str(path)).split('[')[0]
            if run('lsblk','-dnro','TYPE',source) == 'crypt':
                plan = estimate(files, parent)
                if plan['free'] >= plan['required']:
                    choices.append(plan)
        except (OSError, ValueError, subprocess.CalledProcessError):
            continue
    return choices[0] if len(choices) == 1 else dict(files=files)


def recheck(sam, parent, plan):
    current = estimate(contents(sam), parent)
    if any(current[key] != plan.get(key) for key in ('files','parent','device','required')):
        raise ValueError('Backup requirements or destination changed. Review again.')
    if current['free'] < current['required']:
        raise ValueError('Insufficient free space on the backup drive.')
