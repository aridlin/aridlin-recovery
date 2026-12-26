from pathlib import Path
import tempfile
import unittest
import sys
sys.path.insert(0,str(Path(__file__).parents[1]/'live'))
from journal import Journal


class JournalTests(unittest.TestCase):
    def test_share_only_known_events(self):
        with tempfile.TemporaryDirectory() as tmp:
            file=Path(tmp)/'events'
            console,files=Journal(file),Journal(file)
            files.add('Copying')
            console.add('diagnose','Review')
            files.add('hidden filename')
            with file.open('a') as f:
                f.write('["2026-01-01","hidden filename","Completed"]\nnot json\n')
            self.assertEqual(len(files.rows()),2)
            self.assertIn('Copy',console.report())
            self.assertIn('System diagnosis   /   Review',console.report())
            self.assertNotIn('hidden filename',files.report())

    def test_bad_path_does_not_break_operation(self):
        with tempfile.TemporaryDirectory() as tmp:
            file=Path(tmp)/'events'
            file.symlink_to(Path(tmp)/'other')
            seen=Journal(file)
            seen.add('Copying','Failed')
            self.assertIn('Failed',seen.report())
            self.assertTrue(seen.unavailable)
            self.assertFalse((Path(tmp)/'other').exists())
