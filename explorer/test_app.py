"""Isolated keyboard, pointer, window and file tests. Run directly with PyQt6."""
import os
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

os.environ['QT_QPA_PLATFORM'] = 'offscreen'
from PyQt6.QtCore import QPoint, QSettings, Qt, QTimer
from PyQt6.QtGui import QImage
from media import Thumbnails, decode
from PyQt6.QtTest import QTest
from app import Explorer, FILE_STYLE, application, fields, operations, local_files, payload, COPY_TOKEN

K = Qt.Key
M = Qt.KeyboardModifier
Mouse = Qt.MouseButton
app = application()
app.setStyleSheet(app.styleSheet()+FILE_STYLE)
fields.install(app)


def key(k, modifier=M.NoModifier):
    QTest.keyClick(app.focusWidget(), k, modifier)
    QTest.qWait(40)


class TestFiles(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        base = Path(temp.name)
        self.left, self.right = base/'source',base/'target'
        self.left.mkdir()
        self.right.mkdir()
        self.a, self.b = self.left/'a item.txt', self.left/'b file.txt'
        self.a.write_text('First')
        self.b.write_text('Second')
        config = QSettings(str(base/'settings.ini'),QSettings.Format.IniFormat)
        Thumbnails.shared().folder = base/'cache'
        settings = patch('app.QSettings', return_value=config)
        settings.start()
        self.addCleanup(settings.stop)
        self.win = Explorer([self.left,self.right])
        self.win.show()
        QTest.qWait(180)
        self.p,self.q = self.win.panes
        self.p.tree.setFocus()
        self.p.tree.setCurrentIndex(self.p.model.index(str(self.a)))
        self.assertEqual(self.p.selected(),[self.a])

    def tearDown(self):
        for win in list(Explorer.windows):
            if win.shelf:
                win.shelf.close()
            win.close()
        app.clipboard().clear()
        QTest.qWait(35)

    def test_preview_and_keyboard(self):
        seen=[]
        def inspect():
            dialog=app.activeModalWidget()
            if dialog:
                seen.append(dialog.text.toPlainText())
                QTest.keyClick(dialog, K.Key_Right)
                QTest.qWait(90)
                seen.append(dialog.text.toPlainText())
                QTest.keyClick(dialog, K.Key_Space)
                if dialog.isVisible():
                    dialog.reject()
        QTimer.singleShot(100,inspect)
        key(K.Key_Space)
        self.assertEqual(seen,['First','Second'])
        self.assertEqual(self.p.selected(),[self.b])
        self.assertTrue(self.p.tree.hasFocus())

    def test_mixed_and_sort(self):
        for folder in ('Downloads','Documents'):
            directory=self.left/folder
            directory.mkdir()
            old=directory/'a movie.mov'
            new=directory/'z image.png'
            old.touch()
            os.utime(old,(123456,123456))
            image=QImage(80,40,QImage.Format.Format_RGB32)
            image.fill(0x335544)
            self.assertTrue(image.save(str(new)))
            self.p.go(directory)
            QTest.qWait(160)
            self.assertEqual(self.p.model.rows[0].name,new.name)
        self.p.tree.setCurrentIndex(self.p.model.index(0,0))
        strip=self.p.strip
        QTest.mouseClick(strip,Mouse.LeftButton,pos=QPoint(strip.width()-58,34))
        QTest.qWait(300)
        self.assertTrue(self.win.mixed)
        self.assertTrue(self.q.isHidden())
        self.assertTrue(self.p.rail.hit)
        self.assertTrue(any(Thumbnails.shared().folder.glob('*.png')))
        key(K.Key_I,M.ControlModifier|M.ShiftModifier)
        self.assertEqual(self.p.selected(),[old])
        key(K.Key_I,M.ControlModifier|M.ShiftModifier)
        self.assertEqual(self.p.selected(),[new])
        key(K.Key_M,M.ControlModifier)
        self.assertFalse(self.win.mixed)
        self.assertFalse(self.q.isHidden())
        self.assertEqual(self.p.model.rowCount(),2)
        self.p.go(self.right)
        self.p.go(self.left)
        QTest.qWait(120)
        self.assertEqual(self.p.model.folder,self.left)
        self.assertEqual(self.p.model.rowCount(),4)
        self.assertFalse(self.p.model.descending)

    def test_document(self):
        import zipfile
        document=self.left/'example.docx'
        with zipfile.ZipFile(document,'w') as archive:
            archive.writestr('word/document.xml','<document><p><t>Hello</t></p></document>')
        self.assertEqual(decode(document,480)[1],'Hello')

    def test_commands_and_filter(self):
        w = self.win
        result = []
        def choose():
            dialog = app.activeModalWidget()
            if dialog:
                QTest.keyClicks(dialog.search,'focus second')
                result.append(dialog.results.count())
                QTest.keyClick(dialog.search,K.Key_Return)
                if dialog.isVisible():
                    dialog.reject()
        QTimer.singleShot(60,choose)
        key(K.Key_K,M.ControlModifier)
        self.assertEqual(result,[1])
        self.assertIs(w.active,self.q)
        key(K.Key_1,M.ControlModifier)
        self.assertIs(w.active,self.p)
        key(K.Key_J,M.ShiftModifier)
        self.assertEqual(set(self.p.selected()),{self.a,self.b})
        key(K.Key_Slash)
        QTest.keyClicks(app.focusWidget(),'b file')
        key(K.Key_Return)
        self.assertEqual(self.p.selected(),[self.b])
        key(K.Key_Escape)
        self.assertFalse(self.p.search.isVisible())
        key(K.Key_L,M.ControlModifier)
        self.assertTrue(self.p.path.hasFocus())
        key(K.Key_Escape)
        self.assertTrue(self.p.tree.hasFocus())

    def test_rename_create_and_cancel_delete(self):
        def enter(name):
            field = app.focusWidget()
            QTest.keyClicks(field,name)
            QTest.keyClick(field,K.Key_Return)
        QTimer.singleShot(60,lambda:enter('renamed.txt'))
        key(K.Key_F2)
        renamed=self.left/'renamed.txt'
        self.assertEqual(renamed.read_text(),'First')
        self.assertTrue(self.p.tree.hasFocus())
        QTimer.singleShot(60,lambda:enter('Folder'))
        key(K.Key_F7)
        self.assertTrue((self.left/'Folder').is_dir())
        self.p.tree.setCurrentIndex(self.p.model.index(str(renamed)))
        QTimer.singleShot(60,lambda:QTest.keyClick(app.focusWidget(),K.Key_Escape))
        key(K.Key_Delete)
        self.assertTrue(renamed.exists())
        self.assertTrue(self.p.tree.hasFocus())

    def test_shelf(self):
        tree=self.p.tree
        point=tree.visualRect(self.p.model.index(str(self.b))).center()
        for button in (Mouse.MiddleButton,Mouse.LeftButton):
            QTest.mousePress(tree.viewport(),button,pos=point)
        for button in (Mouse.LeftButton,Mouse.MiddleButton):
            QTest.mouseRelease(tree.viewport(),button,pos=point)
        QTest.qWait(40)
        self.assertFalse(self.win.isVisible())
        self.assertEqual(self.win.shelf.paths,[self.b])
        key(K.Key_C,M.ControlModifier)
        self.assertEqual(local_files(app.clipboard().mimeData()),[self.b])
        self.assertTrue(self.win.isVisible())
        key(K.Key_D,M.ControlModifier|M.ShiftModifier)
        self.assertIsNotNone(self.win.shelf)
        key(K.Key_Escape)
        self.assertTrue(self.win.isVisible())
        self.assertEqual(self.b.read_text(),'Second')

    def test_split_and_terminal(self):
        key(K.Key_S,M.ControlModifier|M.ShiftModifier)
        peer=self.win.partner
        self.assertIs(peer.active,self.p)
        self.assertIs(self.p.owner,peer)
        peer.activateWindow()
        QTest.qWait(60)
        with patch('app.shutil.which',return_value='/usr/bin/ghostty'), patch('app.subprocess.Popen') as popen:
            key(K.Key_F9)
            self.assertEqual(popen.call_args.kwargs['cwd'],self.left)
            self.assertIn('--working-directory='+str(self.left),popen.call_args.args[0])
        key(K.Key_S,M.ControlModifier|M.ShiftModifier)
        self.assertEqual(peer.panes,[self.p,self.q])
        self.assertIs(self.q.owner,peer)

    def test_copy_and_move(self):
        key(K.Key_Right,M.ControlModifier)
        QTest.qWait(150)
        self.assertEqual((self.right/self.a.name).read_text(),'First')
        self.win.missing()
        self.assertEqual(self.p.selected(),[self.b])
        key(K.Key_X,M.ControlModifier)
        self.assertTrue(Explorer.our_cut(app.clipboard().mimeData()))
        fake = payload([self.a])
        fake.setData(COPY_TOKEN,b'1')
        self.assertFalse(Explorer.our_cut(fake))
        key(K.Key_F6)
        key(K.Key_V,M.ControlModifier)
        QTest.qWait(150)
        self.assertEqual((self.right/self.b.name).read_text(),'Second')
        self.assertFalse(self.b.exists())

    def test_basket(self):
        item = self.right/'second folder.txt'
        item.write_text('Third')
        key(K.Key_B,M.ControlModifier)
        key(K.Key_2,M.ControlModifier)
        self.q.tree.setCurrentIndex(self.q.model.index(str(item)))
        key(K.Key_B,M.ControlModifier)
        key(K.Key_B,M.ControlModifier|M.ShiftModifier)
        self.assertEqual(self.win.shelf.paths,[self.a,item])
        key(K.Key_C,M.ControlModifier)
        self.assertEqual(local_files(app.clipboard().mimeData()),[self.a,item])
        key(K.Key_B,M.ControlModifier|M.AltModifier)
        self.assertFalse(self.win.basket)
        self.assertTrue(item.is_file() and self.a.is_file())

    @unittest.skipIf(os.name=="nt","Linux file system fallback")
    def test_rename_fallback(self):
        with self.assertRaises(FileExistsError):
            operations.reserved_rename(self.a,self.b)
        with self.assertRaises(FileExistsError):
            operations.reserved_rename(self.left,self.right)
        self.assertEqual(self.b.read_text(),"Second")
        operations.reserved_rename(self.a,self.right/self.a.name)
        self.assertEqual((self.right/self.a.name).read_text(),"First")
        operations.reserved_rename(self.left,self.right/"nested")
        self.assertEqual((self.right/"nested"/self.b.name).read_text(),"Second")

    def test_protection(self):
        with self.assertRaises(FileExistsError):
            operations.rename(self.a,self.b)
        self.assertEqual(self.b.read_text(),'Second')
        with self.assertRaises(ValueError):
            operations.transfer([self.left],self.left)
        operations.transfer([self.left],self.right)
        with self.assertRaises(FileExistsError):
            operations.transfer([self.left],self.right)
        self.assertEqual(operations.digest(self.a),operations.digest(self.right/self.left.name/self.a.name))
        with self.assertRaises(ValueError):
            operations.child(self.left,'../child')


if __name__ == '__main__':
    unittest.main()
