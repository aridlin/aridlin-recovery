import hashlib
import os
from pathlib import Path
import shutil
import sys
import tempfile
import time
import unittest

sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'live'))
import rescue
from rescuemap import surface


def disk(name,seq):
    return {'type':'disk','ro':False,'name':name,'size':32000000,'serial':'test'+name,'model':'USB',
            'disk-seq':seq,'maj:min':str(seq)+':0','log-sec':512,
            'children':[{'name':name+'1','type':'part','fstype':'ext4','size':31000000,
                         'ro':False,'maj:min':str(seq)+':1','uuid':name}]}


class RescueTests(unittest.TestCase):
    def test_map(self):
        info=surface('# ddrescue\n0 + 1\n0 0x7 +\n7 1 -\n8 8 ?',16,cells=4)
        self.assertEqual(info['grid'],'+-??')
        self.assertEqual(info['counts'],{'+':7,'-':1,'?':8})
        for row in ('0 16 x','1 15 +','0 8 +\n6 10 +','0 15 +','0 17 +','0 0 +'):
            with self.assertRaises(ValueError):surface('0 + 1\n'+row,16)

    def test_device_policy(self):
        disks=[disk('sda',1),disk('sdb',2),disk('sdc',3),disk('sdd',4)]
        disks[-1]['children'][0]['mountpoints']=['/']
        choices=rescue.choices(disks,'/dev/sda')
        src,other=choices['sources']
        self.assertEqual([src['name'],other['name']],['sdb','sdc'])
        dst1,dst2=choices['destinations']
        with self.assertRaises(ValueError):rescue.validate(dict(source=src,target=dst1),choices)
        pair=dict(source=src,target=dst2)
        self.assertEqual(rescue.validate(pair,choices),(src,dst2))
        disks[1]['disk-seq']=28
        with self.assertRaises(ValueError):rescue.validate(pair,rescue.choices(disks,'/dev/sda'))

    def test_source_mismatch_and_symlink(self):
        with tempfile.TemporaryDirectory() as tmp:
            folder=Path(tmp)/'job'
            rescue.prepare(folder,dict(source='A'),1,False)
            with self.assertRaises(ValueError):rescue.prepare(folder,dict(source='B'),1,True)
            with self.assertRaises(ValueError):rescue.prepare(folder,dict(source='A'),1,False)
            (folder/'image.raw').symlink_to('/dev/null')
            with self.assertRaises(ValueError):rescue.contents(folder)

    @unittest.skipUnless(shutil.which('ddrescue'),'GNU ddrescue is optional on the development host')
    def test_real_interrupt_resume(self):
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp)
            data=os.urandom(4<<20)
            src=root/'fixture'
            src.write_bytes(data)
            job=root/'job'
            # Rate-limit the first pass so SIGINT arrives during a real copy.
            tool=root/'slow'
            tool.write_text('#!/bin/sh\nexec ddrescue --max-read-rate=1048576 "$@"\n')
            tool.chmod(0o700)
            started=time.monotonic()
            events=[]
            with src.open('rb') as stream:
                fd=stream.fileno()
                args=(f'/proc/self/fd/{fd}',job,dict(test=True),len(data),512)
                rescue.image(*args,False,events.append,lambda:time.monotonic()-started>.5,
                             pass_fds=(fd,),tool=str(tool))
                self.assertEqual(events[-1]['phase'],'PAUSED')
                self.assertLess(events[-1]['counts'].get('+',0),len(data))
                rescue.image(*args,True,events.append,lambda:False,pass_fds=(fd,))
            self.assertEqual(events[-1]['phase'],'COMPLETE')
            self.assertEqual(events[-1]['sha256'],hashlib.sha256(data).hexdigest())
            self.assertEqual((job/'image.raw').read_bytes(),data)
            self.assertEqual(src.read_bytes(),data)
