"""Small Hyprland tiles must retain the title, actions and usable file rows."""
import os
from pathlib import Path
import sys
import tempfile
import unittest

os.environ.setdefault('QT_QPA_PLATFORM','offscreen')
sys.path.insert(0,str(Path(__file__).parents[1]/'live'))
from PyQt6.QtWidgets import QApplication
from files import Files


class TiledFiles(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = QApplication.instance() or QApplication([])

    def test_contract_and_expand(self):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            window = Files(root, root)
            self.addCleanup(window.close)
            window.show()
            for width,height in ((1280,800),(623,386),(623,774),(1280,800)):
                window.resize(width,height)
                self.app.processEvents()
                self.assertEqual(window.width(),width)
                self.assertGreaterEqual(window.title.width(),window.title.sizeHint().width())
                for button in window.bars:
                    self.assertTrue(button.isVisible())
                    self.assertGreaterEqual(button.width(),32)
                    self.assertTrue(button.accessibleName())
                    self.assertEqual(bool(button.text()),width>=900)
                for pane in window.panes:
                    self.assertGreaterEqual(pane.tree.viewport().height(),100)
                    self.assertEqual(pane.strip.isVisible(),height>=516)
                    self.assertTrue(pane.path.isVisible())
