import hashlib
import importlib.util
import tempfile
import unittest
from pathlib import Path

spec = importlib.util.spec_from_file_location('backup', Path(__file__).parents[1] / 'offline/backup.py')
backup = importlib.util.module_from_spec(spec)
spec.loader.exec_module(backup)

class BackupTests(unittest.TestCase):
    def test_roundtrip_and_refusal(self):
        with tempfile.TemporaryDirectory() as root:
            root = Path(root); target = root/'SAM'; target.write_bytes(b'original')
            backup.create(target, root/'backup')
            target.write_bytes(b'modified')
            inode = target.stat().st_ino
            with self.assertRaises(backup.BackupError):
                backup.restore(root/'backup', target, hashlib.sha256(b'other').hexdigest())
            self.assertEqual(target.read_bytes(), b'modified')
            backup.restore(root/'backup', target, hashlib.sha256(b'modified').hexdigest())
            self.assertEqual(target.read_bytes(), b'original')
            self.assertEqual(target.stat().st_ino, inode)
    def test_tamper_and_symlink(self):
        with tempfile.TemporaryDirectory() as root:
            root = Path(root); target = root/'SAM'; target.write_bytes(b'original')
            backup.create(target, root/'backup'); (root/'backup/original.bin').write_bytes(b'tampered')
            with self.assertRaises(backup.BackupError):
                backup.restore(root/'backup', target, hashlib.sha256(b'original').hexdigest())
            link = root/'link'; link.symlink_to(target)
            with self.assertRaises(backup.BackupError): backup.create(link, root/'other')

if __name__ == '__main__': unittest.main()
