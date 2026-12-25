import json
import os
import tempfile
import unittest
from contextlib import redirect_stdout
from io import StringIO
from pathlib import Path
from unittest.mock import Mock, patch

from offline import inspection


class InspectionTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)
        self.mount = self.root / 'mount'
        self.mount.mkdir()
        self.log = self.root / 'audit'
        self.item = dict(path='/dev/example', uuid='test', fstype='ntfs')
        self.run = Mock()
        self.enterContext(patch.object(inspection, 'LOG', self.log))
        self.enterContext(patch('tempfile.mkdtemp', return_value=str(self.mount)))
        self.mounted = self.enterContext(patch('os.path.ismount', side_effect=[True, False]))
        self.flags = self.enterContext(patch('os.statvfs')).return_value
        self.flags.f_flag = os.ST_RDONLY
        self.output = self.enterContext(redirect_stdout(StringIO()))

    def outcomes(self):
        return [json.loads(line)['outcome'] for line in self.log.read_text().splitlines()]

    def test_hibernation_markers(self):
        path = self.mount / 'hiberfil.sys'
        for marker in (b'HIBR', b'hibr', b'wake'):
            path.write_bytes(marker)
            self.assertIn('marker detected', inspection.sleep_state(self.mount))
            self.assertEqual(path.read_bytes(), marker)
        path.write_bytes(bytes(4))
        self.assertIn('Unknown', inspection.sleep_state(self.mount))
        path.unlink()
        path.symlink_to('/dev/zero')
        self.assertIn('Unknown', inspection.sleep_state(self.mount))

    def test_writable_mount_refused(self):
        self.flags.f_flag = 0
        with self.assertRaisesRegex(ValueError, 'read-only'):
            with inspection.inspect_volume(self.item, 'list', self.run):
                self.fail('unexpected access')
        self.run.assert_called_with('umount', str(self.mount))
        self.assertEqual(self.outcomes(), ['started', 'failed'])

    def test_failed_unmount_preserves_files(self):
        self.run.side_effect = [None, OSError('busy')]
        self.mounted.side_effect = [True, True]
        marker = self.mount / 'hiberfil.sys'
        marker.write_bytes(b'hibr')
        with self.assertRaisesRegex(OSError, 'busy'):
            with inspection.inspect_volume(self.item, 'list', self.run):
                pass
        self.assertEqual(marker.read_bytes(), b'hibr')
        self.assertEqual(self.outcomes(), ['started', 'failed'])

    def test_session_audit(self):
        with inspection.inspect_volume(self.item, 'list', self.run):
            self.assertEqual(self.outcomes(), ['started'])
        self.assertEqual(self.outcomes(), ['started', 'succeeded'])
        self.assertFalse(self.mount.exists())
