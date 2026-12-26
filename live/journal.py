"""Small session records. Never retain command output, names, paths or credentials."""
from datetime import datetime
import json
import os
from pathlib import Path
import stat

ACTIONS={
    'diagnose':'System diagnosis', 'boot-check':'Windows boot check', 'check':'Drive check',
    'checksum':'File checksum', 'verify':'Live image verification', 'rescue-image':'Disk rescue', 'apps-copy':'Portable apps',
    'ntfs-bat':'Windows follow-up', 'ntfs-repair':'Boot file replacement',
    'accounts-change':'Account change and backup', 'accounts-rollback':'Account rollback',
    'browse':'Read-only mount', 'memory':'Memory test', 'network':'Network test',
    'Copying':'Copy', 'Moving':'Move', 'Replacing':'File replacement and backup',
    'Deleting':'Delete', 'Creating':'Create', 'Renaming':'Rename'
}
OUTCOMES=('Completed','Review','Failed','Paused','Incomplete','Stopped')


class Journal:
    def __init__(self,path=None):
        self.path=path
        self.entries=[]
        self.unavailable=False

    @classmethod
    def live(cls):
        # The isolated preview and development sessions never share this file.
        directory=Path('/run/user')/str(os.getuid())
        if (Path('/run/arid/device').is_file() and directory.is_dir()
                and directory.stat().st_uid==os.getuid() and directory.stat().st_mode & 0o077==0):
            return cls(directory/'arid-journal.jsonl')
        return cls()

    def open(self,flags):
        fd=os.open(self.path,flags|os.O_NOFOLLOW|os.O_NONBLOCK,0o600)
        info=os.fstat(fd)
        if (not stat.S_ISREG(info.st_mode) or info.st_uid!=os.getuid()
                or info.st_nlink!=1 or info.st_mode & 0o077):
            os.close(fd)
            raise OSError('Unsafe session journal')
        return fd

    def add(self,action,outcome='Completed'):
        if action not in ACTIONS or outcome not in OUTCOMES:return
        entry=(datetime.now().astimezone().isoformat(timespec='seconds'),action,outcome)
        if self.path:
            try:
                fd=self.open(os.O_CREAT|os.O_WRONLY|os.O_APPEND)
                try:
                    if os.fstat(fd).st_size>=2**20:raise OSError('Journal full')
                    os.write(fd,(json.dumps(entry)+'\n').encode())
                finally:
                    os.close(fd)
                return
            except OSError:
                self.unavailable=True
        self.entries.append(entry)
        self.entries=self.entries[-1000:]

    def rows(self):
        rows=[]
        if self.path:
            try:
                with os.fdopen(self.open(os.O_RDONLY),'rb') as f:
                    for raw in f.read(2**20).splitlines():
                        try:
                            entry=json.loads(raw)
                            if (isinstance(entry,list) and len(entry)==3 and
                                    all(isinstance(part,str) for part in entry) and
                                    entry[1] in ACTIONS and entry[2] in OUTCOMES):
                                stamp=datetime.fromisoformat(entry[0])
                                rows.append((stamp.isoformat(timespec='seconds'),*entry[1:]))
                        except (TypeError,ValueError):
                            continue
            except FileNotFoundError:
                pass
            except OSError:
                self.unavailable=True
        return rows+self.entries

    def report(self):
        lines=['ARIDLIN  /  RECOVERY JOURNAL','']
        for stamp,action,outcome in self.rows():
            lines.append(f'{stamp}   {ACTIONS[action]}   /   {outcome}')
        if self.unavailable:lines.append('Some session records may be unavailable.')
        return '\r\n'.join(lines)+'\r\n'
