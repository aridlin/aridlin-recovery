"""Exercise the actual console with synthetic inspection output and no helper process."""
import os
from pathlib import Path
import runpy
import subprocess
import sys
import unittest
from unittest.mock import patch


ROOT = Path(__file__).resolve().parents[1]
SAMPLE = b"""LOCAL ACCOUNTS  /  /dev/sample
000003E9   Morgan   /   enabled   /   Administrators
000003EA   Workshop   /   disabled
2 local accounts, 1 in Administrators.
"""


class AccountConsoleTests(unittest.TestCase):
    def test_account_actions(self):
        # console.py owns its QApplication, so isolate it from other Qt tests.
        subprocess.run([sys.executable, '-I', '-B', __file__], check=True, timeout=20)


def check_console():
    os.environ['QT_QPA_PLATFORM'] = 'offscreen'
    sys.path.insert(0,str(ROOT / 'live'))
    from PyQt6.QtCore import QProcess, Qt
    from PyQt6.QtTest import QTest
    from PyQt6.QtWidgets import QApplication, QFileDialog, QInputDialog, QLabel, QPushButton
    from results import AccountTiles

    with patch.object(QApplication,'exec',return_value=0), \
            patch.object(QProcess,'start') as start, \
            patch.object(QProcess,'readAllStandardOutput',return_value=SAMPLE), \
            patch.object(QFileDialog,'getExistingDirectory',return_value='') as backup, \
            patch.object(QInputDialog,'getText',return_value=('',False)) as prompt:
        console = runpy.run_path(str(ROOT / 'live/console.py'))
        window = console['window']
        window.showNormal()
        window.resize(800,600)
        QApplication.processEvents()
        assert window.displayButton.isVisible()
        outputs=[dict(name='DP-1',width=1920,height=1080,scale=100,x=0,y=0,active=True),
                 dict(name='DP-2',width=1280,height=800,scale=100,x=1920,y=0,active=False)]
        with patch.object(console['displays'].prefs,'detect',return_value=outputs):
            window.displayButton.click()
            assert window.display.currentWidget().count()==2
            window.back()
        with patch.object(window,'rescan'):
            window.accounts()
        for path in ('/dev/sample','/dev/other'):
            window.vol.addItem(path,dict(path=path,fstype='ntfs',mountpoints=[]))
        window.task(['synthetic',console['helper'],'accounts-list','/dev/sample'],'Inspection')
        window.proc.finished.emit(0,QProcess.ExitStatus.NormalExit)
        QApplication.processEvents()
        tiles = window.display.currentWidget().findChild(AccountTiles)
        assert tiles.selected_user() is None
        assert window.pages.verticalScrollBar().maximum() == 0

        # Build the real action sheets, returning Cancel without any writes.
        menus = []
        def cancel(dialog):
            menus.append(dialog)
            return 0
        with patch.object(console['AccountMenu'],'exec',cancel):
            button = tiles.itemWidget(tiles.item(1)).findChild(QPushButton)
            QTest.mouseClick(button,Qt.MouseButton.LeftButton)
            selection = tiles.selected_user()
            assert selection[1] == 'Workshop'
            assert 'Workshop' in [item.text() for item in menus[-1].findChildren(QLabel)]
            enabled = {b.text() for b in menus[-1].findChildren(QPushButton) if b.isEnabled()}
            assert enabled == {'Enable account','Add to Administrators','CANCEL'}

            QTest.keyClick(tiles,Qt.Key.Key_Home)
            QTest.keyClick(tiles,Qt.Key.Key_Return)
            assert 'Morgan' in [item.text() for item in menus[-1].findChildren(QLabel)]
            enabled = {b.text() for b in menus[-1].findChildren(QPushButton) if b.isEnabled()}
            assert enabled == {'Disable account','Remove from Administrators','CANCEL'}
            window.changeAccount(selection)  # No longer the selected card.
            window.vol.setCurrentIndex(1)
            window.changeAccount(tiles.selected_user())  # No longer the selected volume.
            assert len(menus) == 2
        start.assert_called_once()
        backup.assert_not_called()
        prompt.assert_not_called()

        # A cancelled request grants nothing. Reuse approval only for
        # read-only lists on the same volume and disk attachment.
        with patch.object(console['AuthorizationDialog'],'exec',side_effect=[0,1,1,1]) as consent, \
                patch.object(window,'task') as run:
            window.listAccounts()
            run.assert_not_called()
            window.listAccounts()
            window.listAccounts()
            assert consent.call_count == 2 and run.call_count == 2
            window.vol.setCurrentIndex(0)
            window.listAccounts()
            window.listAccounts()
            assert consent.call_count == 3 and run.call_count == 4
            item=window.vol.currentData()
            window.vol.setItemData(0,{**item,'disk-seq':2})
            window.listAccounts()
            assert consent.call_count == 4 and run.call_count == 5


if __name__ == '__main__':
    check_console()
