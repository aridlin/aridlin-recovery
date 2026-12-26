"""Desktop transfers. No shell, implicit overwrite or permanent delete fallback."""
import ctypes
import errno
import os
import shutil
import stat
from hashlib import sha256
from pathlib import Path


def child(directory, name):
    if (not name.strip() or name in ('.', '..') or Path(name).name != name
            or '\x00' in name or (os.name == 'nt' and (':' in name or
            name.endswith((' ', '.')) or Path(name).is_reserved()))):
        raise ValueError('Enter one valid file or folder name.')
    return directory / name


def rename(source, target):
    if os.name == 'nt':
        os.rename(source, target)  # refuses existing targets on Windows
        return
    libc = ctypes.CDLL(None, use_errno=True)
    if hasattr(libc, 'renameat2'):
        if not libc.renameat2(-100, os.fsencode(source), -100, os.fsencode(target), 1):
            return
        error = ctypes.get_errno()
        if error not in (errno.ENOSYS, errno.EINVAL, errno.EOPNOTSUPP):
            raise OSError(error, os.strerror(error), str(target))
    reserved_rename(source, target)


def reserved_rename(source, target):
    # Some FUSE volumes reject RENAME_NOREPLACE. Reserve the destination
    # exclusively first. Never retry a collision with a plain rename.
    info = source.lstat()
    directory = stat.S_ISDIR(info.st_mode)
    if directory:
        if target.parent.resolve().is_relative_to(source.resolve()):
            raise ValueError('Choose a destination outside the selected folder.')
        target.mkdir(mode=0o700)
        reserved = target.lstat()
    else:
        fd = os.open(target, os.O_CREAT | os.O_EXCL | os.O_WRONLY, 0o600)
        try:
            reserved = os.fstat(fd)
        finally:
            os.close(fd)
    try:
        if stamp(reserved) != stamp(target.lstat()):
            raise FileExistsError(f'Destination changed: {target}')
        os.rename(source, target)
    except OSError:
        if os.path.lexists(target) and stamp(reserved) == stamp(target.lstat()):
            if directory:
                target.rmdir()
            else:
                target.unlink()
        raise


def stamp(info):
    return info.st_dev, info.st_ino, info.st_size, info.st_mtime_ns, info.st_ctime_ns


def check():
    from PyQt6.QtCore import QThread
    if QThread.currentThread().isInterruptionRequested():
        raise InterruptedError('Stopped. Completed items remain at the destination.')


def digest(path):
    if path.is_symlink() or not path.is_file():
        raise ValueError('Choose a regular file.')
    with path.open('rb') as f:
        h = sha256()
        while block := f.read(1024 * 1024):
            check()
            h.update(block)
    return h.hexdigest()


def verified_copy(source, target):
    check()
    info = source.lstat()
    if source.is_symlink():
        target.symlink_to(os.readlink(source), target_is_directory=source.is_dir())
    elif getattr(source, 'is_junction', lambda: False)():
        raise ValueError(f'Junction skipped: {source}')
    elif stat.S_ISDIR(info.st_mode):
        target.mkdir(mode=0o700)
        for item in source.iterdir():
            verified_copy(item, target / item.name)
        shutil.copystat(source, target)
    elif stat.S_ISREG(info.st_mode):
        h = sha256()
        def private(path, flags):
            return os.open(path, flags, 0o600)
        with source.open('rb') as src, open(target, 'xb', opener=private) as dst:
            identity = os.fstat(dst.fileno())
            try:
                while block := src.read(1024 * 1024):
                    check()
                    h.update(block)
                    dst.write(block)
                dst.flush()
                os.fsync(dst.fileno())
                if h.hexdigest() != digest(target) or stamp(source.lstat()) != stamp(info):
                    raise OSError(f'File changed during verification: {source}')
            except BaseException:
                dst.close()
                if os.path.samestat(identity, target.lstat()):
                    target.unlink()
                raise
        shutil.copystat(source, target)
    else:
        raise ValueError(f'Special file skipped: {source}')


def transfer(paths, folder, move=False, progress=lambda message: None):
    targets = [folder / p.name for p in paths]
    if len(set(targets)) != len(paths):
        raise ValueError('Two items have the same name.')
    for src, dst in zip(paths, targets):
        if not src.name or (src.is_mount() and not src.is_symlink()):
            raise ValueError('Select items inside the volume.')
        if os.path.lexists(dst):
            raise FileExistsError(f'Already exists: {dst}')
        if not src.is_symlink() and src.is_dir() and folder.resolve().is_relative_to(src.resolve()):
            raise ValueError('Choose a destination outside the selected folder.')
        if move and src.lstat().st_dev != folder.stat().st_dev:
            raise ValueError('For moves between drives, use Copy, then trash the originals after verification.')
    for n, (src, dst) in enumerate(zip(paths, targets), 1):
        check()
        progress(f'{n} / {len(paths)}    {src.name}')
        if move:
            rename(src, dst)
        else:
            verified_copy(src, dst)
    return f'{len(paths)} moved' if move else f'{len(paths)} copied and verified'
