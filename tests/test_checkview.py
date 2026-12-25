"""Presentation of the drive helper and image verifier results."""
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'live'))
try:
    from checkview import drive_summary, image_summary
except ModuleNotFoundError as e:
    if e.name != 'PyQt6':
        raise
    raise unittest.SkipTest('PyQt6 is required for console views') from e
finally:
    sys.path.pop(0)


CHECK = """Read only   /   ntfsfix -n /dev/sda2
Mounting volume ... OK

No errors reported by this check.

Saved  /  ARIDLOG  /  NEXT.txt  +  20261225-122047-c412.txt"""


class DriveCheck(unittest.TestCase):
    def test_ntfs_success_preserves_scope(self):
        _, good, items = drive_summary(CHECK)
        self.assertTrue(good)
        self.assertIn('NTFS', dict(items)['SOURCE'])
        self.assertIn('CHKDSK', dict(items)['NEXT'])
        self.assertIn('20261225-122047-c412.txt', dict(items)['ARIDLOG'])

    def test_missing_usb_not_presented_as_persisted(self):
        text = CHECK.split('Saved')[0] + 'USB report unavailable. Eject ARIDLOG in Files and retry.'
        _, good, items = drive_summary(text)
        self.assertFalse(good)
        self.assertIn('Eject ARIDLOG', dict(items)['USB REPORT'])
        self.assertIn('No errors', dict(items)['CHECK'])

    def test_report_and_warning_are_both_visible(self):
        text = CHECK.replace('Mounting volume ... OK', 'Warning: hibernated. 0 errors.')
        _, good, items = drive_summary(text)
        self.assertFalse(good)
        self.assertIn('hibernated', dict(items)['REVIEW'])
        self.assertIn('ARIDLOG', dict(items))

    def test_last_status_takes_precedence(self):
        text = CHECK.replace('Saved', 'Review results before any repair. Exit code 4.\nSaved')
        _, good, items = drive_summary(text)
        self.assertFalse(good)
        self.assertIn('Exit code 4', dict(items)['CHECK'])

    def test_incomplete(self):
        self.assertFalse(drive_summary('Read only   /   ntfsfix -n /dev/sda2')[1])


class Verification(unittest.TestCase):
    def test_preserve_digest(self):
        digest = '0f' * 32
        text = 'System image verified   /   1234 MiB\nSHA-256   '+digest
        _, good, items = image_summary(text)
        self.assertTrue(good)
        self.assertEqual(dict(items)['SHA-256'], digest)
        self.assertFalse(image_summary(text[:-1])[1])

    def test_failed(self):
        message = 'Checksum mismatch. Reflash the USB.'
        _, good, items = image_summary(message)
        self.assertFalse(good)
        self.assertEqual(dict(items)['RESULT'], message)
