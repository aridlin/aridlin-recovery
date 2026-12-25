import hashlib,json,os,tempfile,unittest
from unittest.mock import patch
from pathlib import Path
from offline import backup, transaction

class TransactionTests(unittest.TestCase):
    def test_apply_and_rollback_on_distinct_filesystems(self):
        checkout=Path(__file__).parents[1]
        with tempfile.TemporaryDirectory(dir=checkout) as first, tempfile.TemporaryDirectory(dir='/tmp') as second:
            target=Path(first)/'SAM';target.write_bytes(b'old-data');inode=target.stat().st_ino
            companion=Path(first)/'SAM.LOG1';companion.write_bytes(b'log-data')
            dest=Path(second)/'backup';log=Path(second)/'audit.jsonl'
            token=transaction.apply(target,b'new-longer-data',dest,log,'volume-1','change',hashlib.sha256(b'old-data').hexdigest(),[companion])
            self.assertEqual(target.read_bytes(),b'new-longer-data');self.assertEqual(target.stat().st_ino,inode)
            journal=json.loads((dest/'operation.json').read_text())
            self.assertEqual(journal['after_sha256'],token['after_sha256'])
            self.assertEqual(journal['volume_id'],'volume-1')
            self.assertEqual(journal['companion_sha256']['SAM.LOG1'],hashlib.sha256(b'log-data').hexdigest())
            with self.assertRaises(transaction.TransactionError):transaction.rollback(target,dest,log,'different-volume')
            self.assertEqual(target.read_bytes(),b'new-longer-data')
            transaction.rollback(target,dest,log,'volume-1')
            self.assertEqual(target.read_bytes(),b'old-data');self.assertEqual(target.stat().st_ino,inode)
            self.assertEqual([json.loads(x)['outcome'] for x in log.read_text().splitlines()],['started','succeeded','started','succeeded'])
    def test_same_filesystem_refused_without_write(self):
        with tempfile.TemporaryDirectory() as root:
            root=Path(root);target=root/'SAM';target.write_bytes(b'original')
            with self.assertRaises(transaction.TransactionError):transaction.apply(target,b'new',root/'backup',root/'log','volume','change',hashlib.sha256(b'original').hexdigest())
            self.assertEqual(target.read_bytes(),b'original')
    def test_write_failure_restores_backup(self):
        checkout=Path(__file__).parents[1]
        with tempfile.TemporaryDirectory(dir=checkout) as first, tempfile.TemporaryDirectory(dir='/tmp') as second:
            target=Path(first)/'SAM';target.write_bytes(b'original')
            dest=Path(second)/'backup';log=Path(second)/'audit.jsonl'
            real_pwrite=os.pwrite; calls=[0]
            def failing_write(fd,data,offset):
                calls[0]+=1
                if calls[0]==1:
                    real_pwrite(fd,data[:2],offset)
                    raise OSError('simulated interruption')
                return real_pwrite(fd,data,offset)
            with patch('offline.transaction.os.pwrite',side_effect=failing_write):
                with self.assertRaises(transaction.TransactionError):transaction.apply(target,b'changed',dest,log,'volume','change',hashlib.sha256(b'original').hexdigest())
            self.assertEqual(target.read_bytes(),b'original')
            self.assertEqual([json.loads(x)['outcome'] for x in log.read_text().splitlines()],['started','failed'])
    def test_audit_failure_prevents_change(self):
        checkout=Path(__file__).parents[1]
        with tempfile.TemporaryDirectory(dir=checkout) as first, tempfile.TemporaryDirectory(dir='/tmp') as second:
            target=Path(first)/'SAM';target.write_bytes(b'original')
            dest=Path(second)/'backup';log=Path(second)/'audit.jsonl'
            with patch('offline.transaction.audit.append',side_effect=OSError('unavailable')):
                with self.assertRaises(OSError):transaction.apply(target,b'changed',dest,log,'volume','change',hashlib.sha256(b'original').hexdigest())
            self.assertEqual(target.read_bytes(),b'original')
            self.assertTrue((dest/'operation.json').is_file())
    def test_change_since_planning_is_refused(self):
        checkout=Path(__file__).parents[1]
        with tempfile.TemporaryDirectory(dir=checkout) as first, tempfile.TemporaryDirectory(dir='/tmp') as second:
            target=Path(first)/'SAM';target.write_bytes(b'current')
            with self.assertRaises(transaction.TransactionError):
                transaction.apply(target,b'candidate',Path(second)/'backup',Path(second)/'log','volume','change',hashlib.sha256(b'old').hexdigest())
            self.assertEqual(target.read_bytes(),b'current')
    def test_changed_registry_log_blocks_rollback(self):
        checkout=Path(__file__).parents[1]
        with tempfile.TemporaryDirectory(dir=checkout) as first, tempfile.TemporaryDirectory(dir='/tmp') as second:
            target=Path(first)/'SAM';target.write_bytes(b'original')
            companion=Path(first)/'SAM.LOG1';companion.write_bytes(b'log')
            dest=Path(second)/'backup';audit=Path(second)/'audit'
            transaction.apply(target,b'changed',dest,audit,'volume','change',hashlib.sha256(b'original').hexdigest(),[companion])
            companion.write_bytes(b'new-log')
            with self.assertRaises(transaction.TransactionError):transaction.rollback(target,dest,audit,'volume')
            self.assertEqual(target.read_bytes(),b'changed')

if __name__ == '__main__': unittest.main()
