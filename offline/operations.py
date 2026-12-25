"""Experimental offline account-operation coordinator; not packaged for use.

The caller must validate the mounted volume, exclusive access, authorization,
reference identity and transaction-log state before invoking this coordinator.
"""
import tempfile
import hashlib
from pathlib import Path
from . import account_plan, backup, transaction
from .registry import HiveError


def execute(sam, *, operation, rid, name, backup_dir, audit_file, volume_id):
    sam=Path(sam)
    if sam.name!='SAM': raise HiveError('Expected the Windows SAM file.')
    before=backup.digest(sam)
    if operation=='clear-password':
        from . import password_plan
        candidate=password_plan.plan(sam,rid,name)
    elif operation in ('enable-account','disable-account'):
        candidate=account_plan.plan(sam,rid,name,operation=='enable-account')
    elif operation in ('add-administrator','remove-administrator'):
        from .group_plan import plan
        with tempfile.TemporaryDirectory(prefix='arid-plan-') as directory:
            out=Path(directory)/'SAM'
            plan(sam,out,rid,name,operation=='add-administrator')
            candidate=out.read_bytes()
    else:
        raise HiveError('Unknown account operation.')
    if hashlib.sha256(candidate).hexdigest()==before:
        raise HiveError('The selected operation would make no change.')
    companions=tuple(p for p in (sam.parent/'SAM.LOG1',sam.parent/'SAM.LOG2') if p.exists() or p.is_symlink())
    safe_name=''.join(c if c.isprintable() else '?' for c in name)[:256]
    details=f'Account {safe_name}; RID {rid:08X}'
    return transaction.apply(sam,candidate,backup_dir,audit_file,volume_id,operation,before,companions,details)
