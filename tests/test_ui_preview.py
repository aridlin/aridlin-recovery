"""Walk the public preview with an isolated Qt application and no live helper."""
from pathlib import Path
import os
import subprocess
import sys
import unittest

ROOT=Path(__file__).resolve().parents[1]


class PreviewTests(unittest.TestCase):
    def test_isolated_window(self):
        subprocess.run([sys.executable,'-I','-B',__file__],check=True,timeout=35)


def run():
    from unittest.mock import patch
    os.environ['QT_QPA_PLATFORM']='offscreen'
    sys.path.insert(0,str(ROOT/'preview'))
    import preview
    from session import ROOT as volume
    from PyQt6.QtWidgets import QApplication,QComboBox,QStyle,QStyleOptionHeader
    from PyQt6.QtTest import QTest
    from PyQt6.QtCore import Qt,QPoint,QProcess,QTimer
    from instruments import Key,dark,leaf
    from shell import Terminal

    def key(name,modifier=Qt.KeyboardModifier.NoModifier):
        QTest.qWait(20)
        target=app.focusWidget()
        assert target is not None, name
        QTest.keyClick(target,getattr(Qt.Key,'Key_'+name),modifier)
        QTest.qWait(20)

    def done():
        for _ in range(25):
            if w.busy:w.advance()
        assert not w.busy

    def fill(button):
        # Sample the painted background away from the icon, text and pattern.
        image=button.grab().toImage()
        inset=round(7*image.devicePixelRatio())
        return image.pixelColor(inset,inset).name()

    def check_focus(title,neighbor):
        primary=next(b for b in w.control.findChildren(Key) if b.text()==title)
        QTest.mouseMove(w,QPoint(5,5))
        primary.setFocus()
        assert fill(primary)==leaf
        key('Tab')
        target=app.focusWidget()
        assert target.text()==neighbor and fill(target)==leaf
        assert fill(primary)==dark
        QTest.mouseMove(primary,primary.rect().center())
        QTest.qWait(260)  # Let the hover animation finish.
        assert fill(primary) not in (dark,leaf) and fill(target)==leaf
        QTest.mouseMove(w,QPoint(5,5))
        QTest.qWait(20)
        assert fill(primary)==dark and target.hasFocus()

    with patch.object(subprocess,'Popen',side_effect=AssertionError('No system processes')), \
            patch.object(QProcess,'start',side_effect=AssertionError('No live commands')):
        app=preview.application()
        w=preview.Preview()
        w.show()
        w.setFocus()
        QTest.qWait(50)
        assert not any(b.primary for b in w.navKeys)
        key('Tab')
        assert w.navKeys[0].hasFocus()
        key('Up')
        assert w.navKeys[-1].hasFocus()
        key('Home')
        key('Down')
        assert w.navKeys[1].hasFocus() and not w.navKeys[0].highlighted()
        key('Return')
        assert w.pageTitle.text()=='FILES & IMAGING'
        check_focus('FILES','DISK IMAGES')
        next(b for b in w.control.findChildren(Key) if b.text()=='DISK RESCUE').click()
        with patch('rescueview.Sheet.exec',return_value=1):
            w.rescueStart.click()
            QTest.qWait(170)
            assert w.busy and w.rescuePanel.pause.isEnabled()
            w.rescuePanel.pause.click()
            assert not w.busy and 'PAUSED' in w.rescuePanel.status.text()
            assert volume/'Archive/Aridlin-Rescue-nvme0n1/rescue.map' in w.session.nodes
            w.rescueResume.click()
            assert w.busy
            w.rescuePanel.pause.click()
        key('Escape')
        assert app.focusWidget().text()=='DISK RESCUE'
        key('Tab')
        key('Return')
        from topology import Topology, ranges, describe
        for parttype in ('0xef','C12A7328-F81F-11D2-BA4B-00A0C93EC93B'):
            assert 'EFI system partition' in describe(dict(parttype=parttype,fstype='vfat',size=1234))
        assert 'EFI system partition' not in describe(dict(parttype='0xc',fstype='vfat',size=1234))
        topo=w.display.currentWidget()
        assert isinstance(topo,Topology)
        assert len(list(ranges(topo.disks[0],620)))==3
        assert topo.rows.count()==4
        w.diskPicker.setCurrentIndex(1)
        assert topo.rows.count()==2
        key('Escape')
        key('Escape')
        assert w.navKeys[1].hasFocus()
        key('End')
        key('Space')
        for _ in range(4):key('Tab')
        assert app.focusWidget().text()=='OFFLINE ACCOUNTS'
        key('Return')
        assert w.pageTitle.text()=='OFFLINE WINDOWS ACCOUNTS'
        assert isinstance(app.focusWidget(),QComboBox)
        key('Tab')
        key('Tab')
        cards=app.focusWidget()
        assert isinstance(cards,preview.AccountTiles)
        key('Home')
        assert cards.selected_user()[1]=='Morgan'
        with patch.object(preview.AccountMenu,'exec',return_value=2),patch.object(preview,'confirm',return_value=True):
            key('Return')
            assert w.session.accounts['Windows'][0][2]=='disabled'
            w.rollbackAccount()
            assert w.session.accounts['Windows'][0][2]=='enabled'
        w.compareAccessibility()
        done()
        w.accountAudit()
        key('Escape')
        assert app.focusWidget().text()=='OFFLINE ACCOUNTS'
        key('Escape')
        assert w.navKeys[-1].hasFocus()

        key('5')
        for _ in range(5):key('Tab')
        assert app.focusWidget().text()=='OFFLINE APPS'
        key('Return')
        assert w.pageTitle.text()=='OFFLINE APPS'
        assert len(w.appChoices)==6
        assert {a.name for a,b in w.appChoices.items() if not b.isEnabled()}=={'Firefox','7-Zip'}
        picked=[a for a in w.appChoices if a.name in ('Notepad++','SumatraPDF')]
        for a in picked:w.appChoices[a].setChecked(True)
        with patch('appview.confirm',return_value=False):
            w.reviewApps(picked)
            assert volume/'Windows/Aridlin Apps' not in w.session.nodes
        with patch('appview.confirm',return_value=True):
            w.reviewApps(picked)
            for _ in picked:
                for _ in range(25):w.advance()
            assert not w.busy
            for a in picked:assert volume/'Windows/Aridlin Apps'/a.name/a.exe in w.session.nodes
            w.reviewApps(picked)
            assert 'already exists' in w.readout.toPlainText()
        key('Escape')
        key('Tab')
        key('Return')
        done()
        assert 'Windows Boot Manager' in w.readout.toPlainText()
        key('Escape')
        key('Escape')
        key('1')
        check_focus('CHECK VOLUME','OPEN READ ONLY')
        w.vol.setCurrentIndex(1)
        w.latest.setChecked(True)
        w.inspect()
        done()
        assert 'dirty' in w.session.nodes[volume/'ARIDLOG/NEXT.txt']
        w.ntfs()
        QTimer.singleShot(15,lambda:app.activeModalWidget().accept())
        w.prepareWindows()
        w.activateWindow()  # The offscreen Qt platform has no window manager.
        assert 'SCAN' in w.session.nodes[volume/'ARIDLOG/Prepare-NTFS.bat']
        w.back()
        key('3')
        from healthview import Dashboard
        assert app.focusWidget().text()=='SYSTEM DIAGNOSIS'
        key('Return')
        done()
        board=w.display.currentWidget()
        assert isinstance(board,Dashboard)
        board.filter.setCurrentText('Storage')
        assert board.cards.count()==4 and w.lastScan.warnings==1
        w.exportHealth()
        assert any(p.name.startswith('Diagnosis-') and 'pending sectors' in content
                   for p,content in w.session.nodes.items())
        key('Escape')
        assert app.focusWidget().text()=='SYSTEM DIAGNOSIS'
        w.driveHealth()
        w.verify()
        done()
        key('Escape')
        key('4')
        with patch.object(preview,'confirm',return_value=True):w.toggleRelay()
        assert w.relay.isVisible()
        w.relay.click()
        assert not w.relay.isVisible()
        w.back()
        QTest.qWait(40)
        key('M')
        assert not w.globe._timer.isActive()
        key('G')
        assert w.pageTitle.text()=='GUIDED RECOVERY'
        assert app.focusWidget().currentText()=='Failing disk'
        key('Tab')
        key('Return')
        assert w.pageTitle.text()=='DISK RESCUE'
        key('Escape')
        assert app.focusWidget().text()=='DISK RESCUE'
        key('Escape')
        key('J')
        assert w.pageTitle.text()=='RECOVERY JOURNAL'
        key('Return')
        assert any(p.name.startswith('Journal-') and 'Disk rescue' in content
                   for p,content in w.session.nodes.items())
        key('Escape')
        key('M')
        assert w.globe._timer.isActive()
        b=w.openFiles()
        b.resize(1024,640)  # Show both columns even on the offscreen platform.
        QTest.qWait(60)
        left,right=b.panes
        assert b.active is left
        for pane in b.panes:
            header=pane.tree.header()
            assert header.isVisible()
            for column in (0,1):
                assert not header.isSectionHidden(column)
                option=QStyleOptionHeader()
                option.initFrom(header)
                option.rect=header.viewport().rect()
                option.rect.setWidth(header.sectionSize(column))
                label=header.style().subElementRect(QStyle.SubElement.SE_HeaderLabel,option,header)
                assert label.height()>=header.fontMetrics().height(), label
        left.go('/Windows/Users/Morgan/Documents')
        left.tree.setCurrentIndex(left.model.index(0,0))
        key('C',Qt.KeyboardModifier.ControlModifier)
        key('F6')
        assert b.active is right
        key('V',Qt.KeyboardModifier.ControlModifier)
        path=volume/'Archive/Recovered/notes.txt'
        assert 'restart' in w.session.nodes[path]
        with patch.object(b,'warn'):right.go('/etc')
        assert right.cwd==path.parent
        term=Terminal(b,w.session,path.parent,None)
        assert term.execute('cat notes.txt')==w.session.nodes[path]
        assert term.execute('cat /etc/passwd')=='No such file or folder'
        assert 'Unknown command' in term.execute('shutdown')
        assert not any(n in sys.modules for n in ('console','fileops','ntfs_repair','recovery_boot','relay','files','probes','rescue','rescuejob','bootcheck'))
        b.close()
        w.close()


if __name__=='__main__':run()
