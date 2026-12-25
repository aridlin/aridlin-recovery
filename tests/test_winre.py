"""Verify recovery media checks without including Microsoft files in the tests."""
from pathlib import Path
import struct
import tempfile
import unittest

from tools import winre


class RecoveryMediaTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)
        self.loader = self.root/winre.LOADER
        self.wim = self.root/winre.WIM
        for path in (self.loader, self.wim, self.root/'boot/boot.sdi',
                     self.root/'efi/microsoft/boot/bcd'):
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_bytes(b'placeholder')
        self.loader.write_bytes(b'MZ'+bytes(58)+struct.pack('<I',64)+b'PE\0\0\x64\x86')
        self.header = bytearray(124)
        self.header[:8] = b'MSWIM\0\0\0'
        self.header[44] = self.header[120] = 1
        self.wim.write_bytes(self.header)

    def test_requires_windows_boot_data(self):
        winre.check(self.root)
        (self.root/'efi/microsoft/boot/bcd').unlink()
        with self.assertRaisesRegex(ValueError, 'bcd'):
            winre.check(self.root)

    def test_refuses_setup_and_nonbootable_images(self):
        for images, boot in ((2, 2), (1, 0), (1, 2)):
            self.header[44], self.header[120] = images, boot
            self.wim.write_bytes(self.header)
            with self.assertRaisesRegex(ValueError, 'single bootable'):
                winre.check(self.root)

    def test_refuses_installer_payload(self):
        (self.wim.parent/'install.wim').write_bytes(b'installer')
        with self.assertRaisesRegex(ValueError, 'installer'):
            winre.check(self.root)

    def test_refuses_other_efi_architectures(self):
        self.loader.write_bytes(self.loader.read_bytes()[:-2]+b'\x64\xaa')
        with self.assertRaisesRegex(ValueError, 'x64'):
            winre.check(self.root)
