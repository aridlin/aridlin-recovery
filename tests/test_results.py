import os
import sys
import unittest
from pathlib import Path
os.environ['QT_QPA_PLATFORM'] = 'offscreen'
sys.path.insert(0,str(Path(__file__).parents[1]/'live'))
from PyQt6.QtCore import Qt
from PyQt6.QtTest import QSignalSpy, QTest
from PyQt6.QtWidgets import QApplication, QPushButton
from results import AccountTiles, account_tiles, audit_rows, parse_accounts

SAMPLE = """Unknown hibernation state. Read only.
On-disk results may omit pending changes.

LOCAL ACCOUNTS  /  /dev/vda2
000003E9   Renée   /   enabled   /   Administrators
000003EA   Workshop   /   disabled; locked; online-linked markers
2 local accounts, 1 in Administrators.
Inspection complete. Volume unmounted. Session audit updated."""


class AccountViews(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = QApplication.instance() or QApplication([])

    def show_tiles(self, callback=None):
        view = account_tiles(SAMPLE, on_action=callback)
        self.addCleanup(view.close)
        view.resize(680,420)
        view.show()
        self.app.processEvents()
        return view.findChild(AccountTiles)

    def test_layout_and_flags(self):
        warning,summary,rows = parse_accounts(SAMPLE)
        self.assertIn('pending changes',warning)
        self.assertEqual(rows[0],('000003E9','Renée','enabled',True))
        self.assertEqual(rows[1][2], 'disabled; locked; online-linked markers')
        tiles = self.show_tiles()
        self.assertEqual(tiles.count(),2)
        self.assertEqual(tiles.visualItemRect(tiles.item(0)).top(),tiles.visualItemRect(tiles.item(1)).top())
        self.assertFalse(tiles.findChildren(QPushButton))

    def test_select_click_blur_and_action_for_another_tile(self):
        rows = parse_accounts(SAMPLE)[2]
        actions = []
        tiles = self.show_tiles(actions.append)
        self.assertIsNone(tiles.selected_user())
        first = tiles.item(0)
        QTest.mouseClick(tiles.itemWidget(first), Qt.MouseButton.LeftButton)
        self.assertEqual(tiles.selected_user(),rows[0])
        tiles.clearFocus()
        self.app.processEvents()
        self.assertFalse(tiles.hasFocus())
        self.assertEqual(tiles.selected_user(),rows[0])
        self.assertEqual(actions,[])

        button = tiles.itemWidget(tiles.item(1)).findChild(QPushButton)
        self.assertTrue(button.isVisible())
        self.assertIn(rows[1][1],button.accessibleName())
        self.assertIn(rows[1][0],button.accessibleName())
        QTest.mouseClick(button,Qt.MouseButton.LeftButton)
        self.assertEqual(actions,[rows[1]])
        self.assertEqual(tiles.selected_user(),rows[1])
        self.assertEqual(len(tiles.selectedItems()),1)

    def test_keyboard_requires_explicit_selection(self):
        rows = parse_accounts(SAMPLE)[2]
        actions = []
        tiles = self.show_tiles(actions.append)
        tiles.setFocus()
        QTest.keyClick(tiles,Qt.Key.Key_Return)
        self.assertIsNone(tiles.selected_user())
        self.assertEqual(actions,[])
        QTest.keyClick(tiles,Qt.Key.Key_Space)
        self.assertEqual(tiles.selected_user(),rows[0])
        QTest.keyClick(tiles,Qt.Key.Key_Right)
        self.assertEqual(tiles.selected_user(),rows[1])
        self.assertEqual(actions,[])
        QTest.keyClick(tiles,Qt.Key.Key_Enter)
        QTest.keyClick(tiles,Qt.Key.Key_Left)
        QTest.keyClick(tiles,Qt.Key.Key_Return)
        self.assertEqual(actions,[rows[1],rows[0]])

    def test_no_action_signal_without_callback(self):
        tiles = self.show_tiles()
        requests = QSignalSpy(tiles.actionRequested)
        QTest.mouseClick(tiles.viewport(), Qt.MouseButton.LeftButton,
                         pos=tiles.visualItemRect(tiles.item(1)).center())
        self.assertEqual(tiles.selected_user(),parse_accounts(SAMPLE)[2][1])
        QTest.keyClick(tiles,Qt.Key.Key_Return)
        self.assertEqual(len(requests),0)

    def test_unrecognized_records_keep_original_output(self):
        self.assertIsNone(account_tiles(SAMPLE.replace('2 local','3 local')))
        self.assertIsNone(account_tiles(SAMPLE.replace('disabled','unknown')))
        self.assertIsNone(audit_rows('invalid record'))

    def test_empty_list(self):
        self.assertEqual(parse_accounts('LOCAL ACCOUNTS  /  /dev/vda2\nNo local accounts found.\n0 local accounts, 0 in Administrators.')[2],[])
