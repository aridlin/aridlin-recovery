import json,tempfile,unittest
from pathlib import Path
from offline import backup, operations
from test_password_plan import fixture

class OperationTests(unittest.TestCase):
    def test_password_candidate_transaction_and_rollback(self):
        checkout=Path(__file__).parents[1]
        with tempfile.TemporaryDirectory(dir=checkout) as first, tempfile.TemporaryDirectory(dir='/tmp') as second:
            sam=Path(first)/'SAM';original=fixture();sam.write_bytes(original)
            log=Path(first)/'SAM.LOG1';log.write_bytes(b'log')
            saved=Path(second)/'backup';audit=Path(second)/'audit.jsonl'
            token=operations.execute(sam,operation='clear-password',rid=1001,name='Alice',backup_dir=saved,audit_file=audit,volume_id='test-volume')
            self.assertNotEqual(sam.read_bytes(),original);self.assertEqual(log.read_bytes(),b'log')
            backup.restore(saved,sam,token['after_sha256']);self.assertEqual(sam.read_bytes(),original)
            self.assertEqual([json.loads(x)['outcome'] for x in audit.read_text().splitlines()],['started','succeeded'])
    def test_wrong_user_does_not_create_backup_or_modify_hive(self):
        checkout=Path(__file__).parents[1]
        with tempfile.TemporaryDirectory(dir=checkout) as first, tempfile.TemporaryDirectory(dir='/tmp') as second:
            sam=Path(first)/'SAM';original=fixture();sam.write_bytes(original);saved=Path(second)/'backup'
            with self.assertRaises(ValueError):
                operations.execute(sam,operation='clear-password',rid=1001,name='wrong',backup_dir=saved,audit_file=Path(second)/'audit',volume_id='test')
            self.assertEqual(sam.read_bytes(),original);self.assertFalse(saved.exists())

if __name__ == '__main__': unittest.main()
