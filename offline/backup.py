"""Private, verified backup primitives for offline recovery operations.

Callers must hold an exclusive lock on the offline volume and validate the
Windows installation. Never use these primitives against a running system.
"""
import hashlib
import json
import os
import secrets
import stat
import tempfile
from pathlib import Path


class BackupError(Exception):
    pass


def digest(path):
    h = hashlib.sha256()
    with open(path, 'rb') as src:
        for chunk in iter(lambda: src.read(1024 * 1024), b''):
            h.update(chunk)
    return h.hexdigest()


def _regular(path):
    st = os.lstat(path)
    if not stat.S_ISREG(st.st_mode) or st.st_nlink != 1:
        raise BackupError('Expected a regular file with one link.')
    return st


def _write_atomic(path, data, mode=0o600):
    path = Path(path)
    fd, temp = tempfile.mkstemp(prefix='.arid-', dir=path.parent)
    try:
        with os.fdopen(fd, 'wb') as out:
            os.fchmod(out.fileno(), mode)
            out.write(data)
            out.flush()
            os.fsync(out.fileno())
        os.replace(temp, path)
        dfd = os.open(path.parent, os.O_RDONLY | os.O_DIRECTORY)
        try: os.fsync(dfd)
        finally: os.close(dfd)
    finally:
        if os.path.exists(temp): os.unlink(temp)


def create(source, destination):
    """Copy one file into a new private backup directory and verify it."""
    source, destination = Path(source), Path(destination)
    before = _regular(source)
    if before.st_size > 128 * 1024 * 1024:
        raise BackupError('Source exceeds the supported size.')
    destination.mkdir(mode=0o700, parents=False, exist_ok=False)
    try:
        os.chmod(destination, 0o700)
        dfd = os.open(destination.parent, os.O_RDONLY | os.O_DIRECTORY)
        try: os.fsync(dfd)
        finally: os.close(dfd)
        # O_NOFOLLOW prevents a symlink substitution at open; fstat checks it again.
        fd = os.open(source, os.O_RDONLY | os.O_NOFOLLOW)
        try:
            current = os.fstat(fd)
            if (current.st_dev, current.st_ino, current.st_size, current.st_mtime_ns) != (before.st_dev, before.st_ino, before.st_size, before.st_mtime_ns):
                raise BackupError('Source changed during backup.')
            with os.fdopen(fd, 'rb') as src:
                fd = -1
                data = src.read()
        finally:
            if fd >= 0: os.close(fd)
        after = _regular(source)
        if (after.st_dev, after.st_ino, after.st_size, after.st_mtime_ns) != (before.st_dev, before.st_ino, before.st_size, before.st_mtime_ns):
            raise BackupError('Source changed during backup.')
        sha = hashlib.sha256(data).hexdigest()
        _write_atomic(destination / 'original.bin', data)
        if digest(destination / 'original.bin') != sha:
            raise BackupError('Backup verification failed.')
        manifest = {'version': 1, 'source_name': source.name, 'sha256': sha, 'size': len(data), 'operation': secrets.token_hex(16)}
        _write_atomic(destination / 'manifest.json', json.dumps(manifest, sort_keys=True).encode())
        return manifest
    except BaseException:
        # Keep any partial backup for investigation; no target data is changed.
        raise


def restore(source, destination, expected_current_hash):
    """Restore verified bytes in place, preserving the target file's metadata.

    This development primitive requires a volume-level exclusive lock, a clean
    offline volume and a durable external backup. A power loss can interrupt the
    write; retry from the backup. It is not yet packaged in the live image.
    """
    source, destination = Path(source), Path(destination)
    _regular(source / 'manifest.json')
    _regular(source / 'original.bin')
    manifest = json.loads((source / 'manifest.json').read_text())
    if manifest.get('version') != 1 or manifest.get('source_name') != destination.name:
        raise BackupError('Backup does not match the target.')
    data = (source / 'original.bin').read_bytes()
    if len(data) != manifest.get('size') or hashlib.sha256(data).hexdigest() != manifest.get('sha256'):
        raise BackupError('Backup verification failed.')
    before = _regular(destination)
    fd = os.open(destination, os.O_RDWR | os.O_NOFOLLOW)
    try:
        current = os.fstat(fd)
        if (before.st_dev, before.st_ino, before.st_size, before.st_mtime_ns) != (current.st_dev, current.st_ino, current.st_size, current.st_mtime_ns):
            raise BackupError('Target changed during rollback.')
        with os.fdopen(os.dup(fd), 'rb') as stream:
            sha = hashlib.sha256()
            for chunk in iter(lambda: stream.read(1024 * 1024), b''): sha.update(chunk)
        if sha.hexdigest() != expected_current_hash:
            raise BackupError('Target has changed; rollback refused.')
        offset = 0
        while offset < len(data):
            written = os.pwrite(fd, data[offset:offset+1024*1024], offset)
            if written <= 0: raise BackupError('Incomplete rollback write.')
            offset += written
        os.ftruncate(fd, len(data))
        os.fsync(fd)
        with os.fdopen(os.dup(fd), 'rb') as stream:
            stream.seek(0)
            sha = hashlib.sha256()
            for chunk in iter(lambda: stream.read(1024 * 1024), b''): sha.update(chunk)
        if sha.hexdigest() != manifest['sha256']:
            raise BackupError('Restored data did not verify.')
    finally:
        os.close(fd)
