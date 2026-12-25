"""Experimental verified file transaction for an exclusively held offline volume.

Not included in the live image. The caller must enforce volume exclusivity,
clean NTFS state, authorization, a durable external backup and audit location.
"""
import fcntl
import hashlib
import json
import os
import stat
from pathlib import Path
from . import audit, backup


class TransactionError(Exception):
    pass


def _hash_fd(fd):
    sha=hashlib.sha256();offset=0
    while True:
        data=os.pread(fd,1024*1024,offset)
        if not data: return sha.hexdigest()
        sha.update(data);offset+=len(data)


def apply(target, candidate, backup_dir, audit_file, volume_id, operation, expected_source_hash, companions=(), details=None):
    """Apply prevalidated bytes after durable backup; return a rollback token."""
    target, backup_dir, audit_file = Path(target), Path(backup_dir), Path(audit_file)
    companions = tuple(companions)
    if not isinstance(candidate, bytes) or not candidate or len(candidate)>128*1024*1024:
        raise TransactionError('Invalid candidate data.')
    if backup_dir.exists(): raise TransactionError('Backup destination already exists.')
    if os.stat(target).st_dev == os.stat(backup_dir.parent).st_dev:
        raise TransactionError('Backup must be on a different filesystem.')
    if os.stat(audit_file.parent).st_dev != os.stat(backup_dir.parent).st_dev:
        raise TransactionError('Audit and backup must use the same persistent filesystem.')
    st=backup._regular(target)
    fd=os.open(target,os.O_RDWR|os.O_NOFOLLOW)
    wrote=False
    try:
        current=os.fstat(fd)
        if (st.st_dev,st.st_ino,st.st_size,st.st_mtime_ns)!=(current.st_dev,current.st_ino,current.st_size,current.st_mtime_ns):
            raise TransactionError('Target changed before operation.')
        fcntl.flock(fd,fcntl.LOCK_EX|fcntl.LOCK_NB)
        old_hash=_hash_fd(fd)
        if old_hash != expected_source_hash:
            raise TransactionError('Target changed after planning; operation refused.')
        manifest=backup.create(target,backup_dir)
        if manifest['sha256']!=old_hash or _hash_fd(fd)!=old_hash:
            raise TransactionError('Target changed during backup.')
        companion_hashes={'SAM.LOG1':None,'SAM.LOG2':None} if target.name=='SAM' else {}
        supplied=set()
        for index, companion in enumerate(companions):
            companion=Path(companion)
            if companion.parent != target.parent or companion.name not in ('SAM.LOG1','SAM.LOG2'):
                raise TransactionError('Unsupported companion file.')
            if companion.name in supplied: raise TransactionError('Duplicate companion file.')
            supplied.add(companion.name)
            companion_manifest=backup.create(companion,backup_dir/('companion-'+str(index)))
            companion_hashes[companion.name]=companion_manifest['sha256']
        for name,expected in companion_hashes.items():
            companion=target.parent/name
            if expected is None:
                if companion.exists() or companion.is_symlink(): raise TransactionError('A registry log appeared during backup.')
            else:
                backup._regular(companion)
                if backup.digest(companion)!=expected:
                    raise TransactionError('A registry log changed during backup.')
        new_hash=hashlib.sha256(candidate).hexdigest()
        journal={'version':1,'volume_id':volume_id,'operation':operation,
                 'backup_id':manifest['operation'],'before_sha256':old_hash,
                 'after_sha256':new_hash,'before_size':current.st_size,'after_size':len(candidate),
                 'companion_sha256':companion_hashes,'details':details}
        backup._write_atomic(backup_dir/'operation.json',json.dumps(journal,sort_keys=True).encode())
        audit.append(audit_file,operation=operation,volume_id=volume_id,outcome='started',backup_id=manifest['operation'],details=details)
        try:
            offset=0
            while offset<len(candidate):
                wrote=True
                size=os.pwrite(fd,candidate[offset:offset+1024*1024],offset)
                if size<=0: raise TransactionError('Incomplete target write.')
                offset+=size
            wrote=True
            os.ftruncate(fd,len(candidate));os.fsync(fd)
            if _hash_fd(fd)!=new_hash: raise TransactionError('Changed file did not verify.')
        except BaseException as exc:
            # Keep the separately verified backup even if recovery itself fails.
            if wrote:
                try: backup.restore(backup_dir,target,_hash_fd(fd))
                except Exception as rollback_exc:
                    raise TransactionError('Write and immediate rollback failed; preserve the backup at '+str(backup_dir)) from rollback_exc
            try: audit.append(audit_file,operation=operation,volume_id=volume_id,outcome='failed',backup_id=manifest['operation'],details=details)
            except Exception: pass
            raise TransactionError('Operation failed; the backup is at '+str(backup_dir)) from exc
        try:
            audit.append(audit_file,operation=operation,volume_id=volume_id,outcome='succeeded',backup_id=manifest['operation'],details=details)
        except Exception as exc:
            raise TransactionError('The change was applied but the success audit could not be saved; backup: '+str(backup_dir)) from exc
        return {'backup_id':manifest['operation'],'before_sha256':old_hash,'after_sha256':new_hash,'backup_dir':str(backup_dir)}
    finally:
        os.close(fd)


def rollback(target, backup_dir, audit_file, volume_id):
    """Restore a recorded operation only when the target still matches it."""
    target, backup_dir, audit_file = Path(target), Path(backup_dir), Path(audit_file)
    journal_path=backup_dir/'operation.json'
    backup._regular(journal_path)
    if journal_path.stat().st_size>16384: raise TransactionError('Invalid operation journal.')
    try: journal=json.loads(journal_path.read_text())
    except (ValueError,OSError) as exc: raise TransactionError('Invalid operation journal.') from exc
    if (journal.get('version')!=1 or journal.get('volume_id')!=volume_id or
            not isinstance(journal.get('operation'),str) or not isinstance(journal.get('backup_id'),str) or
            not isinstance(journal.get('after_sha256'),str) or len(journal['after_sha256'])!=64):
        raise TransactionError('Backup does not match this volume or operation.')
    manifest_path=backup_dir/'manifest.json';backup._regular(manifest_path)
    if manifest_path.stat().st_size>16384: raise TransactionError('Invalid backup manifest.')
    try: manifest=json.loads(manifest_path.read_text())
    except (ValueError,OSError) as exc: raise TransactionError('Invalid backup manifest.') from exc
    if manifest.get('operation')!=journal['backup_id'] or manifest.get('sha256')!=journal.get('before_sha256'):
        raise TransactionError('Backup and journal do not match.')
    companions=journal.get('companion_sha256')
    if target.name=='SAM':
        if not isinstance(companions,dict) or set(companions)!={'SAM.LOG1','SAM.LOG2'}:
            raise TransactionError('Missing registry-log verification data.')
        for name,expected in companions.items():
            companion=target.parent/name
            if expected is None:
                if companion.exists() or companion.is_symlink(): raise TransactionError('Registry logs changed; rollback refused.')
            else:
                backup._regular(companion)
                if backup.digest(companion)!=expected: raise TransactionError('Registry logs changed; rollback refused.')
    operation='rollback:'+journal['operation']; details=journal.get('details')
    audit.append(audit_file,operation=operation,volume_id=volume_id,outcome='started',backup_id=journal['backup_id'],details=details)
    try:
        backup.restore(backup_dir,target,journal['after_sha256'])
    except Exception:
        try: audit.append(audit_file,operation=operation,volume_id=volume_id,outcome='failed',backup_id=journal['backup_id'],details=details)
        except Exception: pass
        raise
    try:
        audit.append(audit_file,operation=operation,volume_id=volume_id,outcome='succeeded',backup_id=journal['backup_id'],details=details)
    except Exception as exc:
        raise TransactionError('Rollback completed but the success audit could not be saved.') from exc
