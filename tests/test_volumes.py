from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from live.volumes import classify


class VolumeArtTests(unittest.TestCase):
    def setUp(self):
        temp = TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        home = Path(temp.name)
        self.root = home / 'Windows Backup USB'
        self.root.mkdir()
        self.block = home / 'block'
        self.block.mkdir()
        usb = home / 'devices/pci/usb3/3-2/block/sdb/sdb1'
        usb.mkdir(parents=True)
        (self.block / 'sdb1').symlink_to(usb)
        (self.block / 'sdb').symlink_to(usb.parent)

    def test_name_does_not_determine_medium(self):
        self.assertEqual(classify(self.root, b'/dev/nvme0n1p2', self.block), 'disk')
        self.assertEqual(classify(self.root, b'/dev/sdb1', self.block), 'usb')
        self.assertEqual(classify(self.root, b'/dev/sdb', self.block), 'usb')

    def test_windows_install_on_internal_and_usb(self):
        (self.root / 'Windows').mkdir()
        self.assertEqual(classify(self.root, b'/dev/sdb1', self.block), 'usb')
        (self.root / 'Windows/System32').mkdir()
        self.assertEqual(classify(self.root, b'/dev/sdb1', self.block), 'winusb')
        self.assertEqual(classify(self.root, b'/dev/sda2', self.block), 'win')

    def test_sd_vs_embedded_mmc(self):
        slot = self.block / 'mmcblk0'
        (slot / 'device').mkdir(parents=True)
        (self.block / 'mmcblk0p1').mkdir()
        for value, expected in [('MMC', 'disk'), ('SD', 'sd')]:
            (slot / 'device/type').write_text(value + '\n')
            self.assertEqual(classify(self.root, b'/dev/mmcblk0p1', self.block), expected)

    def test_disappeared_or_virtual_device(self):
        (self.block / 'sdb1').unlink()
        self.assertEqual(classify(self.root, b'/dev/sdb1', self.block), 'disk')
        self.assertEqual(classify('', b'overlay', self.block), 'disk')
