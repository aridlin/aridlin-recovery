import contextlib
import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch
from offline import write_session


class WriteSessionTests(unittest.TestCase):
    def test_password_operation_is_refused_before_mount(self):
        with patch.object(write_session, 'writable_windows') as mounted:
            with self.assertRaises(ValueError):
                write_session.change({'path':'/dev/vda2'}, '/tmp', 'clear-password', 501, 'Guest', None)
            mounted.assert_not_called()

    def test_backup_must_be_on_writable_device(self):
        with tempfile.TemporaryDirectory() as directory:
            def run(*args):
                return json.dumps({'filesystems':[{'source':'tmpfs','target':directory,'fstype':'tmpfs','options':'rw'}]})
            with patch('offline.write_session.os.path.ismount', return_value=True):
                with self.assertRaises(ValueError):
                    write_session.backup_location(directory, '/dev/vda2', run)

    def test_backup_on_another_partition_of_target_disk_is_refused(self):
        with tempfile.TemporaryDirectory() as directory:
            def run(*args):
                if args[0]=='findmnt':
                    return json.dumps({'filesystems':[{'source':'/dev/vda3','target':directory,'fstype':'ext4','options':'rw'}]})
                return '252:2\n252:0' if args[-1]=='/dev/vda2' else '252:3\n252:0'
            with patch('offline.write_session.os.path.ismount', return_value=True):
                with self.assertRaisesRegex(ValueError, 'different physical drive'):
                    write_session.backup_location(directory, '/dev/vda2', run)

    def test_hibernation_stops_before_writable_mount(self):
        item={'path':'/dev/vda2','fstype':'ntfs','uuid':'123'}
        commands=[]
        def run(*args): commands.append(args)
        @contextlib.contextmanager
        def inspect(*args): yield Path('/test')
        with tempfile.TemporaryDirectory() as directory:
            real_open=__import__('os').open
            with patch('offline.write_session.os.open', wraps=__import__('os').open) as opened, \
                 patch('offline.write_session.inspection.inspect_volume', inspect), \
                 patch('offline.write_session.inspection.sleep_state', return_value='Hibernation or Fast Startup marker detected'):
                # Avoid using the host /run lock in this isolated test.
                opened.side_effect=lambda *a, **k: real_open(str(Path(directory)/'lock'), a[1], 0o600)
                with self.assertRaises(ValueError):
                    with write_session.writable_windows(item, run): pass
        self.assertEqual(commands, [('ntfs-3g.probe', '--readwrite', '/dev/vda2')])

if __name__ == '__main__': unittest.main()
