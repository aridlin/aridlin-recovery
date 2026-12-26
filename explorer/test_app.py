"""Isolated keyboard, pointer, window and file tests. Run directly with PyQt6."""
import os
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

os.environ['QT_QPA_PLATFORM'] = 'offscreen'
from PyQt6.QtCore import QSettings, Qt, QTimer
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
