import unittest
from pathlib import Path
from tempfile import TemporaryDirectory

from live.fileops import transfer


class FileOperations(unittest.TestCase):
    def setUp(self):
        temp = TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        root = Path(temp.name)
        self.file = root / '-notes 01'
        self.file.write_text('original')
        self.folder = root / 'folder'
        self.folder.mkdir()
        self.target = root / 'archive'
        self.target.mkdir()

    def test_batch_conflict_prevents_partial_move(self):
        conflict = self.target / self.file.name
        conflict.write_text('existing')
        with self.assertRaises(ValueError):
            transfer([self.folder, self.file], self.target, True)
        self.assertTrue(self.folder.exists())
        self.assertEqual(self.file.read_text(), 'original')
        self.assertEqual(conflict.read_text(), 'existing')

    def test_reject_descendant_through_link(self):
        link = self.target / 'link'
        link.symlink_to(self.folder)
        with self.assertRaises(ValueError):
            transfer([self.folder], link, False)

    def test_copy_preserves_dangling_link(self):
        (self.folder / 'link').symlink_to('absent')
        transfer([self.folder], self.target, False)
        self.assertEqual((self.target / 'folder/link').readlink(), Path('absent'))

    def test_multiple_move(self):
        transfer([self.file, self.folder], self.target, True)
        self.assertFalse(self.file.exists())
        self.assertFalse(self.folder.exists())
        self.assertTrue((self.target / 'folder').is_dir())
        self.assertEqual((self.target / self.file.name).read_text(), 'original')
