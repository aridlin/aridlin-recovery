import tempfile, unittest
from pathlib import Path
from offline.integrity import compare, compare_hashes, reference_hashes, FILES

class IntegrityTests(unittest.TestCase):
    def test_comparison_and_missing_files(self):
        with tempfile.TemporaryDirectory() as root:
            root=Path(root);a=root/'target';b=root/'reference';a.mkdir();b.mkdir()
            (a/FILES[0]).write_bytes(b'correct');(b/FILES[0]).write_bytes(b'correct')
            (a/FILES[1]).write_bytes(b'changed');(b/FILES[1]).write_bytes(b'original')
            (b/FILES[2]).write_bytes(b'reference')
            statuses=[x['status'] for x in compare(a,b)]
            self.assertEqual(statuses,['matches reference','differs from reference','target missing','reference missing','reference missing'])
    def test_symlink_refused(self):
        with tempfile.TemporaryDirectory() as root:
            root=Path(root);a=root/'a';b=root/'b';a.mkdir();b.mkdir()
            (b/FILES[0]).symlink_to('/etc/passwd')
            with self.assertRaises(OSError):compare(a,b)
    def test_hash_based_comparison_and_validation(self):
        with tempfile.TemporaryDirectory() as root:
            root=Path(root);a=root/'a';b=root/'b';a.mkdir();b.mkdir()
            for name in FILES:
                (a/name).write_bytes(b'same');(b/name).write_bytes(b'same')
            reference=reference_hashes(b)
            (a/FILES[0]).write_bytes(b'different')
            self.assertEqual(compare_hashes(a,reference)[0][1],'differs from reference')
            with self.assertRaises(ValueError):compare_hashes(a,{FILES[0]:'bad'})

if __name__ == '__main__': unittest.main()
