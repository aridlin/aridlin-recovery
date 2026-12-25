"""Read-only Windows inspection for the privileged live helper."""
import os
import stat
import tempfile
from contextlib import contextmanager
from pathlib import Path

from . import audit

LOG = Path('/run/arid/account-audit.jsonl')


def sleep_state(root):
    """Report evidence only. Never infer that writing is safe."""
    try:
        fd = os.open(root / 'hiberfil.sys', os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK)
        try:
            if not stat.S_ISREG(os.fstat(fd).st_mode):
                return 'Unknown hibernation state'
            marker = os.read(fd, 4)
        finally:
            os.close(fd)
    except FileNotFoundError:
        return 'No hibernation file found'
    except OSError:
        return 'Unknown hibernation state'
    if marker.lower() in (b'hibr', b'wake'):
        return 'Hibernation or Fast Startup marker detected'
    return 'Unknown hibernation state'


@contextmanager
def inspect_volume(item, operation, run):
    dev = item['path']
    identity = item.get('uuid') or dev
    state = 'Volume not inspected'

    def record(outcome):
        try:
            audit.append(LOG, operation=operation, volume_id=identity,
                         outcome=outcome, details=state)
        except (audit.AuditError, OSError) as exc:
            raise ValueError('Could not save the session audit entry.') from exc

    record('started')
    try:
        if item['fstype'] != 'ntfs':
            raise ValueError('Select an unlocked, unmounted NTFS Windows volume.')
        # Never recursively clean a mount point if unmount fails.
        directory = tempfile.mkdtemp(prefix='arid-inspect-', dir='/run')
        try:
            run('mount', '-t', 'ntfs-3g', '-o',
                'ro,norecover,nosuid,nodev,noexec,umask=077', dev, directory)
            try:
                if not os.path.ismount(directory) or not os.statvfs(directory).f_flag & os.ST_RDONLY:
                    raise ValueError('Cannot confirm a read-only mount. Inspection stopped.')
                root = Path(directory)
                state = sleep_state(root)
                print(state + '. Read only. Saved sessions are preserved.')
                print('On-disk results may omit pending changes.\n', flush=True)
                yield root
            finally:
                run('umount', directory)
        finally:
            if not os.path.ismount(directory):
                os.rmdir(directory)
    except BaseException:
        record('failed')
        raise
    record('succeeded')
    print('Inspection complete. Volume unmounted. Session audit updated.')
