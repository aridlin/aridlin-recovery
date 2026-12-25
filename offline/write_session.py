"""Guarded offline account changes on an exclusively mounted NTFS volume."""
import fcntl
import json
import os
import secrets
import tempfile
from contextlib import contextmanager
from pathlib import Path

from . import inspection, operations, transaction
from .registry import Hive

OPERATIONS = {'enable-account', 'disable-account', 'add-administrator', 'remove-administrator'}


def backup_location(path, target_device, run, *, private=False):
    """Require a directory on a separately mounted, persistent block volume."""
    path = Path(path)
    if not path.is_absolute() or path != path.resolve() or not path.is_dir():
        raise ValueError('Choose an existing backup directory without symbolic links.')
    record = json.loads(run('findmnt', '-J', '-T', str(path), '-o', 'TARGET,SOURCE,FSTYPE,OPTIONS'))['filesystems'][0]
    source = record['source'].split('[')[0]
    mountpoint = Path(record['target'])
    if (not source.startswith('/dev/') or not os.path.ismount(mountpoint) or
            source == target_device or 'ro' in record['options'].split(',') or
            record['fstype'] in ('squashfs', 'overlay', 'tmpfs')):
        raise ValueError('Choose a writable, separately mounted persistent backup volume.')
    target_devices = set(run('lsblk', '-s', '-n', '-r', '-o', 'MAJ:MIN', target_device).split())
    backup_devices = set(run('lsblk', '-s', '-n', '-r', '-o', 'MAJ:MIN', source).split())
    if not target_devices or not backup_devices or target_devices & backup_devices:
        raise ValueError('Choose a backup volume on a different physical drive.')
    if private and record['fstype'] not in ('ext2','ext3','ext4','xfs','btrfs'):
        raise ValueError('Choose ext4, XFS or Btrfs storage that supports private file permissions.')
    return path


@contextmanager
def writable_windows(item, run):
    if item.get('fstype') != 'ntfs' or not item.get('uuid'):
        raise ValueError('Select an unlocked NTFS Windows volume with a UUID.')
    dev = item['path']
    # Serialize this helper's operations; the NTFS mount itself excludes other users.
    lockfd = os.open('/run/arid-account-write.lock', os.O_CREAT | os.O_RDWR | os.O_NOFOLLOW, 0o600)
    try:
        fcntl.flock(lockfd, fcntl.LOCK_EX | fcntl.LOCK_NB)
        run('ntfs-3g.probe', '--readwrite', dev)
        with inspection.inspect_volume(item, 'write-preflight', run) as root:
            if inspection.sleep_state(root) != 'No hibernation file found':
                raise ValueError('Hibernation state is not known to be safe. Fully shut down Windows with hibernation disabled.')
            sam = root / 'Windows/System32/config/SAM'
            if not sam.is_file() or root not in sam.resolve().parents:
                raise ValueError('No Windows account database was found on this volume.')
            Hive(sam)  # Reject a hive needing transaction-log replay.
        run('ntfs-3g.probe', '--readwrite', dev)
        directory = tempfile.mkdtemp(prefix='arid-write-', dir='/run')
        try:
            run('mount', '-t', 'ntfs-3g', '-o', 'rw,norecover,nosuid,nodev,noexec,umask=077', dev, directory)
            try:
                if not os.path.ismount(directory) or os.statvfs(directory).f_flag & os.ST_RDONLY:
                    raise ValueError('Cannot confirm a writable mount.')
                root = Path(directory)
                if inspection.sleep_state(root) != 'No hibernation file found':
                    raise ValueError('Hibernation state changed; operation refused.')
                sam = root / 'Windows/System32/config/SAM'
                if not sam.is_file() or root not in sam.resolve().parents:
                    raise ValueError('No Windows account database was found.')
                Hive(sam)
                yield sam
                os.sync()
            finally:
                run('umount', directory)
        finally:
            if not os.path.ismount(directory): os.rmdir(directory)
    finally:
        os.close(lockfd)


def change(item, backup_parent, operation, rid, name, run, plan=None):
    if operation not in OPERATIONS or type(rid) is not int or not 0 < rid <= 0xffffffff or not isinstance(name, str) or not name or len(name) > 256:
        raise ValueError('Invalid account operation.')
    from . import backup_space
    if not isinstance(plan, dict) or item['uuid'] != plan.get('uuid'):
        raise ValueError('Review the backup for this volume before applying the change.')
    parent = backup_location(backup_parent, item['path'], run, private=True)
    with writable_windows(item, run) as sam:
        if sam.stat().st_dev == parent.stat().st_dev:
            raise ValueError('Backup must be on another filesystem.')
        backup_space.recheck(sam, parent, plan)
        destination = parent / ('arid-backup-' + secrets.token_hex(8))
        result = operations.execute(sam, operation=operation, rid=rid, name=name,
                                    backup_dir=destination, audit_file=parent/'arid-account-audit.jsonl',
                                    volume_id=item['uuid'])
    return result


def rollback(item, backup_dir, run):
    directory = Path(backup_dir)
    parent = backup_location(directory.parent, item['path'], run)
    if directory.parent != parent or directory.is_symlink() or not directory.is_dir() or not directory.name.startswith('arid-backup-'):
        raise ValueError('Select a recovery backup directory.')
    with writable_windows(item, run) as sam:
        if sam.stat().st_dev == directory.stat().st_dev:
            raise ValueError('Backup must be on another filesystem.')
        transaction.rollback(sam, directory, parent/'arid-account-audit.jsonl', item['uuid'])
