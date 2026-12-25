import os
import sys
import unittest
from pathlib import Path
os.environ['QT_QPA_PLATFORM'] = 'offscreen'
sys.path.insert(0,str(Path(__file__).parents[1]/'live'))
from PyQt6.QtWidgets import QApplication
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

    def test_layout_and_flags(self):
        warning,summary,rows = parse_accounts(SAMPLE)
        self.assertIn('pending changes',warning)
        self.assertEqual(rows[0],('000003E9','Renée','enabled',True))
        self.assertEqual(rows[1][2], 'disabled; locked; online-linked markers')
        view = account_tiles(SAMPLE)
        view.resize(680,420)
        view.show()
        self.app.processEvents()
        tiles = view.findChild(AccountTiles)
        self.assertEqual(tiles.count(),2)
        self.assertEqual(tiles.visualItemRect(tiles.item(0)).top(),tiles.visualItemRect(tiles.item(1)).top())
        view.close()

    def test_unrecognized_records_keep_original_output(self):
        self.assertIsNone(account_tiles(SAMPLE.replace('2 local','3 local')))
        self.assertIsNone(account_tiles(SAMPLE.replace('disabled','unknown')))
        self.assertIsNone(audit_rows('invalid record'))

    def test_empty_list(self):
        self.assertEqual(parse_accounts('LOCAL ACCOUNTS  /  /dev/vda2\nNo local accounts found.\n0 local accounts, 0 in Administrators.')[2],[])
