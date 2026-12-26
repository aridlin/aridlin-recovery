import sys
import struct
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0,str(Path(__file__).parents[1]/'live'))
from bootcheck import GLOBAL,inspect,firmware


class BootTests(unittest.TestCase):
    def test_partial_windows_and_symlink(self):
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp)
            system=root/'Windows/System32'
            system.mkdir(parents=True)
            (system/'winload.efi').write_bytes(b'MZ')
            (system/'ntoskrnl.exe').symlink_to('winload.efi')
            rows=list(inspect(root,'sample','ntfs'))
            self.assertEqual([x['state'] for x in rows],['INFO','INFO','REVIEW','REVIEW'])

    def test_efi_and_bcd(self):
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp)
            boot=root/'EFI/Microsoft/Boot'
            boot.mkdir(parents=True)
            (boot/'BCD').write_bytes(b'regf')
            (boot/'bootmgfw.efi').write_bytes(b'broken')
            rows=list(inspect(root,'sample','vfat'))
            self.assertEqual([x['state'] for x in rows],['REVIEW','INFO'])

    def test_variable_order(self):
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp)
            self.assertEqual(next(firmware(root))['state'],'UNKNOWN')
            (root/('BootOrder-'+GLOBAL)).write_bytes(struct.pack('<IHHH',7,3,7,5))
            (root/('Boot0003-'+GLOBAL)).write_bytes(struct.pack('<IIH',7,1,0)+'Test\0'.encode('utf-16-le'))
            (root/('Boot0005-'+GLOBAL)).write_bytes(struct.pack('<IIHH',7,1,33,0))
            rows=list(firmware(root))
            self.assertIn('Active   /   Test',rows[0]['detail'])
            self.assertEqual([x['state'] for x in rows],['INFO','UNKNOWN','REVIEW'])
