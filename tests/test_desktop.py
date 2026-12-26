"""Portable host checks, window controls and display configuration regression tests."""
import hashlib
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch

ROOT=Path(__file__).resolve().parents[1]
sys.path[:0]=[str(ROOT/'desktop'),str(ROOT/'live')]
import backend
import displayprefs as prefs
from diagnosis import drive


class DesktopTests(unittest.TestCase):
    def test_windows_drive(self):
        target={'fstype':'NTFS','volume':'D:'}
        self.assertEqual(backend.filesystem_command(target,True)[1:],['D:'])
        for bad in ['','C: /f','/dev/sda','X:/']:
            with self.assertRaises(ValueError):
                backend.filesystem_command(dict(target,volume=bad),True)
        for health,state in [('Healthy','PASS'),('Warning','REVIEW'),('Unknown','UNKNOWN')]:
            self.assertEqual(drive(dict(name='Disk 0',size=1000,health=dict(windows=health))).state,state)

    def test_linux_drive(self):
        part=dict(name='sdb1',fstype='ext4',mounted=False,uuid='sample',size=128,type='part')
        self.assertEqual(backend.filesystem_command(part,False)[-2:],['-fn','/dev/sdb1'])
        for bad in [dict(mounted=True),dict(children=[{}]),dict(name='../sda'),dict(fstype='swap')]:
            with self.assertRaises(ValueError):
                backend.filesystem_command(dict(part,**bad),False)
        with patch.object(backend,'WINDOWS',False),patch.object(Path,'is_file',return_value=True), \
                patch.object(backend.probes,'records',return_value=[dict(part,uuid='other')]), \
                patch.object(subprocess,'run') as command:
            with self.assertRaises(ValueError):backend.check(part)
            command.assert_not_called()

    def test_checksum(self):
        with tempfile.TemporaryDirectory() as folder:
            f=Path(folder)/'a'
            f.write_bytes(b'abc')
            self.assertEqual(backend.checksum(f,lambda _:None),hashlib.sha256(b'abc').hexdigest())

    def test_frame(self):
        subprocess.run([sys.executable,'-I','-B',__file__],timeout=30,check=True)


class LayoutTests(unittest.TestCase):
    def setUp(self):
        self.screens=[dict(name='DP-1',x=0,y=0,width=3840,height=2160,scale=200,active=True),
                      dict(name='HDMI-A-1',x=1920,y=0,width=1600,height=900,scale=125,active=False)]
        self.config=prefs.current(self.screens,True)

    def test_restore(self):
        restored=prefs.decode(prefs.encode(self.config))
        self.assertTrue(prefs.matches(restored,self.screens))
        self.assertFalse(prefs.compatible(restored,self.screens[:1]))
        self.assertIn('1920x0',prefs.commands(restored,True)[2])
        restored['vertical']=True
        self.assertIn('0x1080',prefs.commands(restored,True)[2])
        self.assertFalse(prefs.matches(restored,self.screens))

    def test_settings_are_data(self):
        for bad in [dict(main='bad'),dict(still='yes'),dict(command='test'),dict(screens=[])]:
            with self.assertRaises(ValueError):prefs.encode(dict(self.config,**bad))
        for bad in [dict(name='D";bad'),dict(scale=900),dict(name='DP-1'),dict(width=0)]:
            with self.assertRaises(ValueError):
                prefs.commands(dict(self.config,screens=[self.config['screens'][0],
                               dict(self.config['screens'][1],**bad)]),True)
        with self.assertRaises(ValueError):prefs.decode(b' '*4097)

    def test_x11(self):
        raw='DP-1 connected primary 1920x1080+0+0\nHDMI-1 connected 1280x720+1920+0'
        with patch.object(prefs,'run',return_value=raw):
            config=prefs.current(prefs.detect(False),False)
            self.assertEqual(prefs.commands(config,False),['xrandr','--output','DP-1','--pos','0x0',
                '--primary','--output','HDMI-1','--pos','1920x0'])


if __name__=='__main__':
    os.environ.update(QT_QPA_PLATFORM='offscreen',ARID_REDUCED_MOTION='1')
    from app import Desktop,application
    from titlebar import WindowButton
    from PyQt6.QtCore import Qt
    from PyQt6.QtTest import QTest
    app=application()
    w=Desktop()
    w.show()
    QTest.qWait(50)
    assert w.windowFlags() & Qt.WindowType.FramelessWindowHint
    assert len(w.titleBar.grips)==8
    w.titleBar.maximize.click()
    QTest.qWait(30)
    assert w.isMaximized() and w.titleBar.maximize.accessibleName()=='Restore'
    QTest.mouseDClick(w.titleBar,Qt.MouseButton.LeftButton)
    QTest.qWait(30)
    assert not w.isMaximized()
    w.resize(2560,1440)
    QTest.qWait(100)
    assert w.globe._data[0]==1600
    controls={b.accessibleName():b for b in w.findChildren(WindowButton)}
    controls['Minimize'].click()
    assert w.isMinimized()
    w.showNormal()
    controls['Close'].click()
    assert not w.isVisible()
    # Exercise the production event loop's explicit teardown, including SIP.
    from app import run
    from PyQt6 import sip
    from PyQt6.QtCore import QTimer
    QTimer.singleShot(30,w.close)
    assert run(app,w)==0
    assert sip.isdeleted(w) and sip.isdeleted(app)
