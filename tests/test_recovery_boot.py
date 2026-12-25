"""Use ordinary temporary files for firmware and a recording fake for every command."""
import subprocess
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from live import recovery_boot


ENTRY = 'Windows-Recovery'
SELECT = ('bootctl', 'set-oneshot', ENTRY)
CLEAR = ('bootctl', 'set-oneshot', '')
REBOOT = ('systemctl', 'reboot')
LABEL = ('lsblk', '-dno', 'LABEL', '/dev/sdb2')


def variable(*items):
    # efivarfs attributes, then a NUL-terminated UTF-16LE string list.
    return b'\x07\x00\x00\x00' + ('\0'.join(items) + '\0').encode('utf-16-le')


class RecoveryBootTests(unittest.TestCase):
    def setUp(self):
        guard = patch('subprocess.Popen', side_effect=AssertionError('Unexpected external command'))
        guard.start()
        self.addCleanup(guard.stop)
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.runtime = Path(tmp.name) / 'live'
        self.firmware = Path(tmp.name) / 'efi'
        variables = self.firmware / 'efivars'
        variables.mkdir(parents=True)
        self.choices = variables / ('LoaderEntries-' + recovery_boot.LOADER_GUID)
        self.once = variables / ('LoaderEntryOneShot-' + recovery_boot.LOADER_GUID)
        self.choices.write_bytes(variable('Recovery', 'Recovery-Basic', ENTRY))
        self.menu = self.runtime / 'disc' / 'limine.conf'
        self.menu.parent.mkdir(parents=True)
        template = Path(__file__).parents[1] / 'boot' / 'winre.conf'
        self.menu.write_bytes(template.read_bytes())
        self.disk = self.runtime / 'device'
        self.disk.write_text('/dev/sdb\n')
        self.commands = []
        self.label = 'ARIDEFI'
        self.selection = ENTRY
        self.failure = None

    def run_fake(self, *args):
        self.commands.append(args)
        if args[:3] == LABEL[:3]:
            return self.label
        if args == SELECT:
            if self.selection is not None:
                self.once.write_bytes(variable(self.selection))
        elif args == CLEAR:
            self.once.unlink()
        elif args == REBOOT:
            self.assertEqual(self.once.read_bytes(), variable(ENTRY))
        else:
            self.fail(f'Unexpected command {args!r}')
        if args == self.failure:
            raise subprocess.CalledProcessError(1, args)

    def restart(self):
        recovery_boot.restart(self.runtime, self.run_fake, self.firmware)

    def test_selects_verified_entry_on_the_live_usb(self):
        for disk, part in [('sdb', 'sdb2'), ('vdaa', 'vdaa2'),
                           ('nvme0n1', 'nvme0n1p2'), ('mmcblk1', 'mmcblk1p2')]:
            with self.subTest(disk=disk):
                self.disk.write_text('/dev/' + disk + '\n')
                self.commands.clear()
                self.once.unlink(missing_ok=True)
                self.assertTrue(recovery_boot.available(self.runtime, self.firmware))
                self.restart()
                check = (*LABEL[:3], '/dev/' + part)
                self.assertEqual(self.commands, [check, SELECT, REBOOT])
                self.assertEqual(self.once.read_bytes(), variable(ENTRY))

    def test_rejects_missing_uefi_and_incomplete_media(self):
        self.assertFalse(recovery_boot.available(self.runtime, self.firmware / 'missing'))
        for menu in (b'/Windows Recovery backup\n', b'/Recovery\n', b'\xff', None):
            with self.subTest(menu=menu):
                if menu is None:
                    self.menu.unlink()
                else:
                    self.menu.write_bytes(menu)
                self.assertFalse(recovery_boot.available(self.runtime, self.firmware))
                with self.assertRaises(ValueError):
                    self.restart()
        self.assertEqual(self.commands, [])

    def test_rejects_optical_media_partitions_and_invalid_device_paths(self):
        for source in ('/dev/sr0', '/dev/sdb3', '/dev/nvme0n1p1', '/dev/sda/../sdb', ''):
            with self.subTest(source=source):
                self.disk.write_text(source)
                with self.assertRaises(ValueError):
                    self.restart()
        self.assertEqual(self.commands, [])

    def test_wrong_volume_label_blocks_selection(self):
        self.label = 'ARIDLOG'
        with self.assertRaisesRegex(ValueError, 'Reconnect'):
            self.restart()
        self.assertEqual(self.commands, [LABEL])

    def test_requires_exact_loader_entry(self):
        for value in (variable(ENTRY + '-old'), variable('Recovery'), b'\x07\0\0\0\xff', None):
            with self.subTest(value=value):
                self.commands.clear()
                if value is None:
                    self.choices.unlink()
                else:
                    self.choices.write_bytes(value)
                with self.assertRaisesRegex(ValueError, 'boot menu'):
                    self.restart()
                self.assertEqual(self.commands, [LABEL])

    def test_preserves_an_existing_one_shot_even_if_it_matches(self):
        for selected in (ENTRY, 'Another-OS'):
            with self.subTest(selected=selected):
                self.commands.clear()
                self.once.write_bytes(variable(selected))
                with self.assertRaisesRegex(ValueError, 'already set'):
                    self.restart()
                self.assertEqual(self.commands, [LABEL])
                self.assertEqual(self.once.read_bytes(), variable(selected))

    def test_missing_or_changed_readback_prevents_restart_without_clearing_it(self):
        for selected in (None, 'Another-OS'):
            with self.subTest(selected=selected):
                self.commands.clear()
                self.once.unlink(missing_ok=True)
                self.selection = selected
                with self.assertRaisesRegex(ValueError, 'boot menu'):
                    self.restart()
                self.assertEqual(self.commands, [LABEL, SELECT])
                if selected:
                    self.assertEqual(self.once.read_bytes(), variable(selected))
                else:
                    self.assertFalse(self.once.exists())

    def test_failed_selection_or_restart_rolls_back_our_own_one_shot(self):
        for failure, expected in [(SELECT, [LABEL, SELECT, CLEAR]),
                                  (REBOOT, [LABEL, SELECT, REBOOT, CLEAR])]:
            with self.subTest(failure=failure):
                self.commands.clear()
                self.failure = failure
                with self.assertRaisesRegex(ValueError, 'boot menu'):
                    self.restart()
                self.assertEqual(self.commands, expected)
                self.assertFalse(self.once.exists())
