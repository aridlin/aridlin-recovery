"""Read-only comparison against an independently supplied known-good baseline.

A hash match proves equality to the supplied baseline, not its authenticity or
version. No system files are changed by this module.
"""
import hashlib
import os
import stat
from pathlib import Path

FILES = ('utilman.exe', 'sethc.exe', 'osk.exe', 'Narrator.exe', 'Magnify.exe')


def _hash_file(directory, name):
    root = os.open(directory, os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW)
    try:
        fd = os.open(name, os.O_RDONLY | os.O_NOFOLLOW, dir_fd=root)
        try:
            info = os.fstat(fd)
            if not stat.S_ISREG(info.st_mode) or info.st_size > 256*1024*1024:
                raise ValueError('Not a supported regular file.')
            sha = hashlib.sha256()
            with os.fdopen(fd, 'rb') as src:
                fd = -1
                for chunk in iter(lambda: src.read(1024*1024), b''): sha.update(chunk)
            return sha.hexdigest()
        finally:
            if fd >= 0: os.close(fd)
    finally: os.close(root)


def compare(system32, baseline):
    """Return equality results; the caller must establish baseline provenance."""
    result=[]
    for name in FILES:
        item={'file':name}
        try: item['reference_sha256'] = _hash_file(Path(baseline), name)
        except FileNotFoundError:
            item['status']='reference missing';result.append(item);continue
        try: item['target_sha256'] = _hash_file(Path(system32), name)
        except FileNotFoundError:
            item['status']='target missing';result.append(item);continue
        item['status']='matches reference' if item['target_sha256']==item['reference_sha256'] else 'differs from reference'
        result.append(item)
    return result


def reference_hashes(baseline):
    """Hash the fixed file set from a user-selected reference directory."""
    return {name: _hash_file(Path(baseline), name) for name in FILES}


def compare_hashes(system32, reference):
    """Compare against previously calculated hashes, without asserting trust."""
    import re
    if set(reference) != set(FILES) or not all(isinstance(v, str) and re.fullmatch(r'[0-9a-f]{64}', v) for v in reference.values()):
        raise ValueError('Invalid reference hashes.')
    results=[]
    for name in FILES:
        try: actual=_hash_file(Path(system32),name)
        except FileNotFoundError:
            results.append((name,'missing'));continue
        results.append((name,'matches reference' if actual==reference[name] else 'differs from reference'))
    return results
