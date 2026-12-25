"""Filesystem operations run on the Files worker thread."""
import hashlib
import os
import stat
import subprocess
from tempfile import NamedTemporaryFile


def _regular(path):
    info = path.lstat()
    if not stat.S_ISREG(info.st_mode):
        raise ValueError('Choose regular files only. Links and folders cannot be replaced.')
    return (info.st_dev, info.st_ino, info.st_mode, info.st_size, info.st_mtime_ns, info.st_ctime_ns)


def _copy_verified(src, out):
    digest = hashlib.sha256()
    fd = os.open(src, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK)
    with os.fdopen(fd, 'rb') as original:
        if not stat.S_ISREG(os.fstat(fd).st_mode):
            raise ValueError('The selected file changed. Try again.')
        while chunk := original.read(1024 * 1024):
            out.write(chunk)
            digest.update(chunk)
    out.flush()
    os.fsync(out.fileno())
    out.seek(0)
    if hashlib.file_digest(out, 'sha256').digest() != digest.digest():
        raise OSError('Copy verification failed. The target was not replaced.')


class Replacement:
    """Keep the exact two selections stable across confirmation and copying."""
    def __init__(self, source, target):
        self.source = source
        self.target = target
        self.backup = target.with_name(target.name + '.bak')
        self.expected = (_regular(source), _regular(target))
        if self.expected[0][:2] == self.expected[1][:2]:
            raise ValueError('The copied file and target are the same file.')
        if os.path.lexists(self.backup):
            raise ValueError(f'Backup already exists. Move it before replacing this file.\n{self.backup}')
        if not os.access(target, os.W_OK):
            raise PermissionError('The selected file is read only.')

    def _check(self):
        if (_regular(self.source), _regular(self.target)) != self.expected:
            raise ValueError('A selected file changed. Review the files and try again.')

    def apply(self):
        self._check()
        with NamedTemporaryFile(dir=self.target.parent, prefix='.arid-', delete=False) as staged:
            try:
                _copy_verified(self.source, staged)
                os.fchmod(staged.fileno(), self.expected[1][2] & 0o777)
                self._check()
                # Create the backup exclusively. Never follow or overwrite an
                # existing name, including a link created after confirmation.
                fd = os.open(self.backup, os.O_CREAT | os.O_EXCL | os.O_RDWR, 0o600)
                try:
                    with os.fdopen(fd, 'w+b') as out:
                        _copy_verified(self.target, out)
                    self._check()
                except Exception:
                    self.backup.unlink(missing_ok=True)
                    raise
                os.replace(staged.name, self.target)
            except BaseException:
                try:
                    os.unlink(staged.name)
                except FileNotFoundError:
                    pass
                raise


def transfer(paths, destination, move):
    targets = [destination / src.name for src in paths]
    if len(set(targets)) != len(paths):
        raise ValueError('Two items have the same name.')
    for src, dst in zip(paths, targets):
        if os.path.lexists(dst):
            raise ValueError(f'{dst.name} already exists. Rename it first.')
        if not src.is_symlink() and src.is_dir() and destination.resolve().is_relative_to(src.resolve()):
            raise ValueError('Choose a destination outside the selected folder.')
    for src, dst in zip(paths, targets):
        cmd = ['mv'] if move else ['cp','-a','--no-preserve=ownership']
        run(cmd + ['--update=none-fail','-T','--',str(src),str(dst)])
        if move and os.path.lexists(src):
            raise ValueError(f'Could not move {src.name}.')


def run(args):
    result = subprocess.run(args, stdin=subprocess.DEVNULL, capture_output=True,
                            text=True, errors='replace')
    if result.returncode:
        raise OSError(result.stderr.strip() or 'Operation failed.')
