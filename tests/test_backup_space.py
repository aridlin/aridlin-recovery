from contextlib import nullcontext
from pathlib import Path
from tempfile import TemporaryDirectory
from types import SimpleNamespace
import unittest
from unittest.mock import patch

from offline import backup, backup_space, inspection, write_session


class ScopeTests(unittest.TestCase):
    def setUp(self):
        temp = TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)
        self.sam = self.root/'Windows/System32/config/SAM'
        self.sam.parent.mkdir(parents=True)
        self.sam.write_bytes(b'a' * 65536)
        self.dest = self.root/'archive'
        self.dest.mkdir()
        self.item = dict(path='/dev/vda2', uuid='example', size=2**40)

    def test_only_affected_files_and_no_copy_on_review(self):
        self.sam.with_name('SAM.LOG2').write_bytes(b'log')
        self.sam.with_name('SOFTWARE').touch()
        with patch.object(inspection, 'inspect_volume', return_value=nullcontext(self.root)), \
             patch.object(write_session, 'backup_location', return_value=self.dest), \
             patch('os.statvfs', return_value=SimpleNamespace(f_frsize=4096, f_bavail=256)):
            plan = backup_space.review(self.item, str(self.dest), None)
            self.assertEqual(plan['files'], {'SAM':65536, 'SAM.LOG2':3})
            self.assertLess(plan['required'], plan['free'])
            self.assertEqual(plan['free'], 1024**2)
            self.assertEqual(list(self.dest.iterdir()), [])
            self.item['size'] *= 10
            self.assertEqual(plan, backup_space.review(self.item,str(self.dest),None))

    def test_recheck_refuses_new_logs_or_insufficient_free_space(self):
        plan = backup_space.estimate(backup_space.contents(self.sam), self.dest)
        with patch('os.statvfs', return_value=SimpleNamespace(f_frsize=self.dest.stat().st_blksize, f_bavail=1)):
            with self.assertRaisesRegex(ValueError,'Insufficient'):
                backup_space.recheck(self.sam,self.dest,plan)
        self.sam.with_name('SAM.LOG1').touch()
        with self.assertRaisesRegex(ValueError,'changed'):
            backup_space.recheck(self.sam,self.dest,plan)

    def test_linked_log_refused(self):
        self.sam.with_name('SAM.LOG2').symlink_to(self.sam)
        with self.assertRaises(backup.BackupError):
            backup_space.contents(self.sam)

    def test_only_one_suitable_encrypted_mount_is_suggested(self):
        with patch.object(inspection,'inspect_volume',return_value=nullcontext(self.root)), \
             patch.object(Path,'is_dir',return_value=True), patch.object(Path,'iterdir',return_value=[self.dest]), \
             patch('os.path.ismount',return_value=True), patch.object(write_session,'backup_location',return_value=self.dest):
            for kind in ('crypt','part'):
                result=backup_space.review(self.item,'',lambda *args:kind)
                self.assertEqual('parent' in result,kind=='crypt')
