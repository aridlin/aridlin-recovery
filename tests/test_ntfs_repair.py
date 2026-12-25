"""Non-privileged regression tests for the repair gate."""
from hashlib import sha256
from pathlib import Path
from tempfile import TemporaryDirectory
import sys
import unittest
from unittest.mock import patch

sys.path.insert(0,str(Path(__file__).parents[1]/'live'))
import ntfs_repair as ntfs


class RepairTests(unittest.TestCase):
    def test_independent_permissions(self):
        for dirty in (False,True):
            for unclean in (False,True):
                for sleeping in (False,True):
                    state = dict(dirty=dirty,unclean=unclean,discard=sleeping)
                    for recover in (False,True):
                        for discard in (False,True):
                            choices = dict(recover=recover,discard=discard)
                            if ((dirty or unclean) and not recover) or (sleeping and not discard):
                                with self.assertRaises(ValueError):
                                    ntfs.options(state,choices)
                            else:
                                flags = ntfs.options(state,choices).split(',')
                                self.assertEqual('recover' in flags,dirty or unclean)
                                self.assertEqual('remove_hiberfile' in flags,sleeping)
        with self.assertRaises(ValueError):
            ntfs.options(dict(dirty=True,discard=True),dict(recover=1,discard='yes'))

    def test_target_must_be_existing_regular_and_without_backup(self):
        name = ntfs.TARGETS[-1]
        with TemporaryDirectory() as folder:
            root = Path(folder)
            file = root/name
            file.parent.mkdir(parents=True)
            file.write_bytes(b'old')
            self.assertEqual(ntfs.target(root,name),file)
            with self.assertRaises(ValueError):
                ntfs.target(root,'../test')
            backup = root/(name+'.bak')
            backup.symlink_to(root/'missing')
            with self.assertRaises(ValueError):
                ntfs.target(root,name)
            backup.unlink()
            file.rename(backup)
            other = file.with_suffix('.orig')
            backup.rename(other)
            file.symlink_to(other)
            with self.assertRaises(ValueError):
                ntfs.target(root,name)

    def test_stale_review_and_bad_source_do_not_mount(self):
        data = b'OTTO'+bytes(257)
        review = dict(name=ntfs.TARGETS[-1],old='original',size=500,available=1<<25,
                      dirty=False,discard=False)
        request = dict(new=sha256(data).hexdigest(),review=review.copy())
        with patch.object(ntfs,'mounted') as mount:
            for changed in (dict(old='different'),dict(dirty=True),dict(discard=True)):
                with self.assertRaises(ValueError):
                    ntfs.repair({},review|changed,request,data,None)
            with self.assertRaises(ValueError):
                ntfs.repair({},review,request,b'wrong'+data,None)
            mount.assert_not_called()
        for bad in (b'',data,b'MZ'+bytes(300)):
            with self.assertRaises(ValueError):
                ntfs.validate_source(ntfs.TARGETS[0],bad)
