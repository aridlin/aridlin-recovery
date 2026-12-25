import os, sys, unittest
from pathlib import Path
os.environ['QT_QPA_PLATFORM'] = 'offscreen'
sys.path.insert(0, str(Path(__file__).parents[1] / 'live'))
from PyQt6.QtCore import Qt
from PyQt6.QtTest import QTest
from PyQt6.QtWidgets import QApplication
from authorization import AuthorizationDialog, PHRASE

class AuthorizationTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls): cls.app = QApplication.instance() or QApplication([])
    def test_exact_typed_phrase(self):
        dlg = AuthorizationDialog()
        self.assertFalse(dlg.confirm.isEnabled())
        QTest.keyClicks(dlg.entry, PHRASE[:-1]); self.assertFalse(dlg.confirm.isEnabled())
        QTest.keyClicks(dlg.entry, PHRASE[-1]); self.assertTrue(dlg.confirm.isEnabled())
        QTest.keyClick(dlg.entry, Qt.Key.Key_Backspace); self.assertFalse(dlg.confirm.isEnabled())
    def test_paste_is_ignored(self):
        dlg = AuthorizationDialog(); self.app.clipboard().setText(PHRASE)
        QTest.keyClick(dlg.entry, Qt.Key.Key_V, Qt.KeyboardModifier.ControlModifier)
        self.assertFalse(dlg.confirm.isEnabled()); self.assertEqual(dlg.entry.text(), '')

if __name__ == '__main__': unittest.main()
