import os
from pathlib import Path
import struct
import tempfile
import unittest
from unittest.mock import patch
import worker


def fixture(f):
    mbr = bytearray(512)
    mbr[0] = 0xeb
    mbr[510:] = b'\x55\xaa'
    for i, (kind, start) in enumerate([(0x83,72), (0xef,68), (12,76), (12,80)]):
        struct.pack_into('<B3xB3xII',mbr,446+16*i,128 if not i else 0,kind,start,4)
        if i:
            fat = bytearray(512)
            fat[11:13] = b'\0\x02'
            fat[510:] = b'\x55\xaa'
            fat[82:90] = b'FAT32   '
            if i>=2:
                fat[71:82] = (b'ARIDLOG' if i==3 else b'ARIDTOOLS').ljust(11)
                struct.pack_into('<II',fat,28,start,4)
            f.seek(start*512)
            f.write(fat)
    f.seek(0)
    f.write(mbr)
    f.seek(32768)
    f.write(b'\x01CD001\x01'.ljust(40)+b'ARIDREC'.ljust(32))
    f.truncate(84*512)


class WriterTests(unittest.TestCase):
    def setUp(self):
        self.src = tempfile.TemporaryFile()
        self.addCleanup(self.src.close)
        fixture(self.src)
        self.src.flush()

    def test_roundtrip(self):
        size,digest = worker.inspect_image(self.src,'',lambda _:None)
        with tempfile.TemporaryFile() as usb:
            worker.write_verified(self.src,usb,size,digest,lambda *_:None)
            self.src.seek(0)
            usb.seek(0)
            self.assertEqual(self.src.read(),usb.read())

    def test_bad_layout(self):
        for offset in (450, 76*512+71, 80*512+71, 32768):
            with tempfile.TemporaryFile() as f:
                fixture(f)
                f.seek(offset)
                f.write(b'!')
                self.assertRaises(ValueError,worker.layout,f)

    def test_bad_checksum(self):
        self.assertRaises(ValueError,worker.inspect_image,self.src,'0'*64,lambda _:None)

    def test_block_guard(self):
        for path in ('/dev/sda','sda1','nvme0n1','../sda'):
            self.assertRaises(ValueError,worker.identity,path,10,0)
        with tempfile.TemporaryDirectory() as root, patch.object(worker,'SYS',Path(root)/'usb3'):
            node = worker.SYS/'sdzzz'
            for folder in ('queue','device','holders','sdzzz1/holders'):
                (node/folder).mkdir(parents=True,exist_ok=True)
            data = {'device/model':'Test','removable':'1','device/type':'0','ro':'0','size':'1000',
                    'queue/logical_block_size':'512','diskseq':'91','dev':'242:0','sdzzz1/dev':'242:1'}
            for field,value in data.items():
                (node/field).write_text(value)
            self.assertEqual(worker.identity('sdzzz',32000,0)[1],91)
            self.assertRaises(ValueError,worker.identity,'sdzzz',999999,0)
            self.assertRaises(ValueError,worker.identity,'sdzzz',32000,os.makedev(242,1))
            for field,value in [('removable','0'),('ro','1'),('queue/logical_block_size','4096')]:
                (node/field).write_text(value)
                self.assertRaises(ValueError,worker.identity,'sdzzz',1,0)
                (node/field).write_text(data[field])
            (node/'sdzzz1/holders/dm-1').touch()
            self.assertRaises(ValueError,worker.identity,'sdzzz',1,0)
