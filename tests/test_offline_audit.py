import importlib.util, json, os, tempfile, unittest
from pathlib import Path
spec = importlib.util.spec_from_file_location('audit', Path(__file__).parents[1] / 'offline/audit.py')
audit = importlib.util.module_from_spec(spec); spec.loader.exec_module(audit)

class AuditTests(unittest.TestCase):
    def test_append_and_permissions(self):
        with tempfile.TemporaryDirectory() as root:
            path=Path(root)/'audit.jsonl'
            audit.append(path, operation='backup', volume_id='test', outcome='started')
            audit.append(path, operation='backup', volume_id='test', outcome='succeeded', backup_id='123')
            lines=[json.loads(line) for line in path.read_text().splitlines()]
            self.assertEqual([x['outcome'] for x in lines], ['started','succeeded'])
            self.assertEqual(os.stat(path).st_mode & 0o777, 0o600)
    def test_symlink_refused(self):
        with tempfile.TemporaryDirectory() as root:
            target=Path(root)/'target';target.write_text('unchanged');link=Path(root)/'log';link.symlink_to(target)
            with self.assertRaises(OSError): audit.append(link, operation='backup', volume_id='test', outcome='started')
            self.assertEqual(target.read_text(),'unchanged')

if __name__ == '__main__': unittest.main()
