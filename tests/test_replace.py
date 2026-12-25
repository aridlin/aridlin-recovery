from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

from live.fileops import Replacement


class ReplaceTests(unittest.TestCase):
    def setUp(self):
        temp = TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)
        self.src = self.root / 'copy'
        self.src.write_bytes(b'new')
        self.dst = self.root / 'original'
        self.dst.write_bytes(b'old')
        self.bak = self.root / 'original.bak'

    def test_backup_before_replace(self):
        self.dst.chmod(0o640)
        Replacement(self.src,self.dst).apply()
        self.assertEqual(self.bak.read_bytes(),b'old')
        self.assertEqual(self.src.read_bytes(),b'new')
        self.assertEqual(self.dst.read_bytes(),b'new')
        self.assertEqual(self.dst.stat().st_mode & 0o777, 0o640)
        self.assertEqual(set(self.root.iterdir()),{self.src,self.dst,self.bak})

    def test_existing_backup_after_confirmation(self):
        op = Replacement(self.src,self.dst)
        self.bak.write_bytes(b'keep')
        with self.assertRaises(FileExistsError):
            op.apply()
        self.assertEqual(self.bak.read_bytes(),b'keep')
        self.assertEqual(self.dst.read_bytes(),b'old')

    def test_refuse_non_files_and_same_file(self):
        link = self.root / 'link'
        link.symlink_to(self.src)
        alias = self.root / 'alias'
        alias.hardlink_to(self.dst)
        for src,dst in [(alias,self.dst),(link,self.dst),(self.src,link),(self.root,self.dst),(self.src,self.root)]:
            with self.assertRaises(ValueError):
                Replacement(src,dst)

    def test_refuse_changed_target(self):
        op = Replacement(self.src,self.dst)
        self.dst.write_bytes(b'changed')
        with self.assertRaises(ValueError):
            op.apply()
        self.assertEqual(self.dst.read_bytes(),b'changed')

    def test_verification_failure_leaves_original(self):
        with patch('live.fileops.hashlib.file_digest') as verify:
            verify.return_value.digest.return_value = b'wrong'
            with self.assertRaises(OSError):
                Replacement(self.src,self.dst).apply()
        self.assertEqual(self.dst.read_bytes(),b'old')
        self.assertEqual(set(self.root.iterdir()),{self.src,self.dst})
