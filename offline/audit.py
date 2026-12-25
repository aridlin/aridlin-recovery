"""Append-only local operation summaries for offline recovery."""
import datetime
import fcntl
import json
import os
import stat
from pathlib import Path


class AuditError(Exception):
    pass


def append(path, *, operation, volume_id, outcome, backup_id=None, details=None):
    """Record an operation outcome without passwords or credential material."""
    if not all(isinstance(value, str) and value for value in (operation, volume_id, outcome)):
        raise AuditError('Operation, volume ID and outcome are required.')
    if outcome not in ('started', 'succeeded', 'failed', 'refused'):
        raise AuditError('Invalid audit outcome.')
    if details is not None and not isinstance(details, str):
        raise AuditError('Audit details must be plain text.')
    record = {'timestamp': datetime.datetime.now(datetime.timezone.utc).isoformat(timespec='seconds'),
              'operation': operation, 'volume_id': volume_id, 'outcome': outcome}
    if backup_id is not None: record['backup_id'] = backup_id
    if details is not None: record['details'] = details
    encoded = (json.dumps(record, ensure_ascii=True, sort_keys=True) + '\n').encode('ascii')
    if len(encoded) > 16384: raise AuditError('Audit record is too large.')
    fd = os.open(Path(path), os.O_WRONLY | os.O_APPEND | os.O_CREAT | os.O_NOFOLLOW, 0o600)
    try:
        st = os.fstat(fd)
        if not stat.S_ISREG(st.st_mode) or st.st_nlink != 1:
            raise AuditError('Invalid audit file.')
        fcntl.flock(fd, fcntl.LOCK_EX)
        view = memoryview(encoded)
        while view:
            count = os.write(fd, view)
            if count <= 0: raise AuditError('Could not write audit record.')
            view = view[count:]
        os.fsync(fd)
    finally:
        os.close(fd)
