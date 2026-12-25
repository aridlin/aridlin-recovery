import os
from pathlib import Path
import sys
import unittest
os.environ.setdefault('QT_QPA_PLATFORM','offscreen')
sys.path.insert(0,str(Path(__file__).parents[1]/'live'))
from PyQt6.QtWidgets import QApplication
from dumbass import mask, contours
from results import report


class PrintTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = QApplication.instance() or QApplication([])

    def test_all_54_screens(self):
        seen = set()
        for family in range(6):
            order = mask(family,8)
            self.assertEqual(sorted(order),list(range(64)))
            for level in range(9):
                self.assertEqual(mask(family,level),order[:8*level])
            seen.add(order)
        self.assertEqual(len(seen),6)

    def test_single_scroll_frame_and_continuous_print(self):
        panel = report([('Sample','Text','#86ee76')]*3)
        panel.resize(640,350)
        panel.show()
        self.app.processEvents()
        self.assertEqual(panel.pressFrame.size(),panel.size())
        self.assertFalse(panel.mask().isEmpty())
        base = panel.grab().toImage()
        panel.widget().active = 2
        self.assertNotEqual(base,panel.grab().toImage())
        panel.close()
        ink = contours(160,360,'#86ee76').toImage()
        self.assertNotEqual(ink.copy(0,0,160,120),ink.copy(0,120,160,120))
        self.assertNotEqual(ink,contours(160,360,'#86ee76',1).toImage())
