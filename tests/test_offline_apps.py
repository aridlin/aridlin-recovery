"""Use miniature ZIPs and fake volumes. Never mount or run a Windows app."""
from contextlib import contextmanager, redirect_stdout
from dataclasses import replace
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch
import hashlib
import io
import json
import sys
import tempfile
import unittest
import zipfile

sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'live'))
from appcatalog import APPS
from offline import apps


class OfflineApps(unittest.TestCase):
    def setUp(self):
        temp=tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root=Path(temp.name)
        kernel=self.root/'Windows/System32/kernel32.dll'
        kernel.parent.mkdir(parents=True)
        kernel.write_bytes(b'MZ'+bytes(58)+(64).to_bytes(4,'little')+b'PE\0\0\x64\x86')
        self.app=next(a for a in APPS if a.name=='VLC')
        self.payload=b'example'
        self.archive=self.root/self.app.archive
        with zipfile.ZipFile(self.archive,'w') as z:
            z.writestr(self.app.prefix+self.app.exe,self.payload)
        self.app=replace(self.app,sha256=hashlib.sha256(self.archive.read_bytes()).hexdigest(),size=len(self.payload))
        self.item=dict(uuid='disk',path='/dev/sample',fstype='ntfs')
        self.request=dict(uuid='disk',apps=['VLC'])
        self.dest=self.root/apps.FOLDER/self.app.name
        self.writes=0

    @contextmanager
    def read(self,*args):
        yield self.root

    @contextmanager
    def write(self,item,run,validate):
        root=validate(self.root)
        self.writes+=1
        yield root

    def dispatch(self,action='apps-review'):
        out=io.StringIO()
        with patch.object(apps,'APPS',[self.app]),patch.object(apps,'MEDIA',self.root), \
             patch.object(apps.inspection,'inspect_volume',self.read), \
             patch.object(apps.write_session,'writable_windows',self.write),redirect_stdout(out):
            apps.dispatch(action,self.item,io.BytesIO(json.dumps(self.request).encode()),lambda *a:None)
        return out.getvalue()

    def review(self):
        plan=json.loads(self.dispatch().splitlines()[-1])
        self.assertFalse(self.dest.exists())
        self.assertEqual(self.writes,0)
        self.request['required']=plan['required']
        return plan

    def test_one_new_folder_only(self):
        self.review()
        self.assertIn('Verified portable copy',self.dispatch('apps-copy'))
        self.assertEqual((self.dest/'vlc.exe').read_bytes(),self.payload)
        self.assertEqual(list(self.dest.parent.iterdir()),[self.dest])
        with self.assertRaisesRegex(ValueError,'already exists'):
            self.dispatch('apps-copy')
        self.assertEqual(self.writes,1)

    def test_tampering_between_review_and_copy(self):
        self.review()
        self.archive.write_bytes(b'changed')
        with self.assertRaisesRegex(ValueError,'SHA-256'):
            self.dispatch('apps-copy')
        self.assertEqual(self.writes,0)

    def test_low_space_and_changed_target(self):
        self.review()
        with patch('os.statvfs',return_value=SimpleNamespace(f_frsize=4096,f_bavail=0)):
            with self.assertRaisesRegex(ValueError,'space'):
                self.dispatch('apps-copy')
        self.item['uuid']='different'
        with self.assertRaisesRegex(ValueError,'volume changed'):
            self.dispatch('apps-copy')
        self.assertEqual(self.writes,0)

    def test_unsafe_targets(self):
        (self.root/'hiberfil.sys').write_bytes(b'hibr')
        with self.assertRaisesRegex(ValueError,'hibernation'):
            self.dispatch()
        (self.root/'hiberfil.sys').unlink()
        (self.root/apps.FOLDER).symlink_to(self.root/'Windows')
        with self.assertRaisesRegex(ValueError,'redirected'):
            self.dispatch()
        self.assertEqual(self.writes,0)

    def test_failure_removes_staging_only(self):
        self.review()
        with patch.object(zipfile.ZipFile,'read',side_effect=OSError('write error')):
            with self.assertRaisesRegex(ValueError,'Failed: VLC'):
                self.dispatch('apps-copy')
        self.assertFalse(self.dest.exists())
        self.assertFalse(list(self.dest.parent.glob('.arid-*')))

    def test_catalog_and_paths(self):
        self.assertEqual(len(APPS),6)
        for names in (['Firefox'],['7-Zip'],['VLC','VLC'],['../VLC'],[]):
            with self.assertRaises(ValueError):
                apps.selection(dict(uuid='disk',apps=names),self.item)
        for path in ('../escape','C:/bad','a\\b','/absolute'):
            with zipfile.ZipFile(io.BytesIO(),'w') as z:
                z.writestr(self.app.prefix+path,b'test')
                with self.assertRaisesRegex(ValueError,'Unsafe'):
                    apps.members(self.app,z)
