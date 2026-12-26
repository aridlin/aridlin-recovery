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
        QTest.mouseClick(strip,Mouse.MiddleButton,pos=QPoint(strip.width()-58,34))
        QTest.qWait(300)
        self.assertTrue(self.win.mixed)
        self.assertTrue(self.q.isHidden())
        self.assertTrue(self.p.rail.hit)
        self.assertTrue(any(Thumbnails.shared().folder.glob('*.png')))
        key(K.Key_I,M.ControlModifier|M.ShiftModifier)
        self.assertEqual(self.p.model.rowCount(),0)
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

    def test_folder_art(self):
        from navigation import SYMBOLS
        from folderart import platter
        from PyQt6.QtGui import QPainter
        marks=set(SYMBOLS.values())|{'home'}
        for height in (57,68):
            pictures=set()
            for mark in marks:
                frames=set()
                for angle in (0,90,210):
                    pic=QImage(116,height,QImage.Format.Format_ARGB32)
                    pic.fill(0)
                    painter=QPainter(pic)
                    painter.translate(58,34)
                    platter(painter,True,angle,mark,height)
                    painter.end()
                    frames.add(bytes(pic.constBits().asstring(pic.sizeInBytes())))
                self.assertGreater(len(frames),1,mark)
                pictures.add(frozenset(frames))
            self.assertEqual(len(pictures),len(marks))

    def test_tab_history_and_drops(self):
        from navigation import FOLDER_MIME
        from PyQt6.QtCore import QMimeData,QPointF
        from PyQt6.QtGui import QDropEvent
        p=self.p
        self.win.resize(1440,900)
        QTest.qWait(100)
        plus=p.layout().itemAt(1).itemAt(2).widget()
        self.assertTrue(p.rect().contains(plus.geometry()))
        self.assertTrue(self.win.sidebar.rect().contains(self.win.sidebar.heading.itemAt(2).widget().geometry()))
        p.go(self.right)
        p.go(self.left)
        QTest.qWait(140)
        p.tree.setCurrentIndex(p.model.index(str(self.b)))
        QTest.mouseClick(p.strip,Mouse.LeftButton,pos=QPoint(p.strip.width()-50,30))
        self.assertTrue(p.history.isVisible())
        self.assertEqual(p.history.count(),1)
        data=QMimeData()
        data.setData(FOLDER_MIME,p.history.item(0).text().encode())
        def drop(widget):
            event=QDropEvent(QPointF(6,7),Qt.DropAction.CopyAction,data,Mouse.LeftButton,M.NoModifier)
            widget.dropEvent(event)
            self.assertTrue(event.isAccepted())
            QTest.qWait(130)
        drop(p.tabs)
        self.assertEqual(p.cwd,self.right)
        self.assertEqual(p.tabs.count(),2)
        self.assertFalse(p.tabs.live.recent)
        drop(p.tabs)
        self.assertEqual(p.tabs.count(),2)
        key(K.Key_Tab,M.ControlModifier)
        QTest.qWait(100)
        self.assertEqual(p.cwd,self.left)
        self.assertEqual(p.selected(),[self.b])
        self.assertEqual(p.tabs.live.recent[0],self.right)
        self.q.go(self.left)
        drop(self.q.tree)
        self.assertEqual(self.q.cwd,self.right)
        self.assertFalse((self.left/self.right.name).exists())
        drop(self.win.places.area)
        self.assertIn(str(self.right),self.win.pins())
        self.win.places.pin(self.right)
        self.assertFalse(self.win.pins())
        p.tree.setFocus()
        key(K.Key_W,M.ControlModifier)
        self.assertEqual(p.tabs.count(),1)
        key(K.Key_T,M.ControlModifier|M.ShiftModifier)
        QTest.qWait(110)
        self.assertEqual(p.cwd,self.left)
        self.assertEqual(p.tabs.count(),2)
        self.assertEqual(p.selected(),[self.b])

        p.tabs.moveTab(1,0)
        close=p.tabs.tabButton(1,p.tabs.ButtonPosition.RightSide)
        self.assertIn(self.right.name,close.accessibleName())
        QTest.mouseClick(close,Mouse.LeftButton)
        self.assertEqual(p.tabs.count(),1)
        self.assertEqual(p.cwd,self.left)
        self.assertTrue(self.b.exists())

    def test_mixed_pages_and_layout(self):
        from preview import arrange
        from PyQt6.QtCore import QSize
        for width in (160,330,430,700,1100):
            sizes=[QSize(w,h) for w,h in [(1,480),(132,77),(320,320),(80,200),(480,10),(220,330),(24,24)]]
            boxes=[]
            y=0
            for height,rect,_ in arrange(width,sizes):
                r=rect.translated(0,y)
                self.assertTrue(r.isValid() and r.right()<width and r.top()>=0)
                self.assertFalse(any(r.intersects(b) for b in boxes))
                boxes.append(r)
                y+=height
            self.assertGreater(len({b.height() for b in boxes}),2)
        (self.left/'bad.png').write_text('bad')
        for n in range(26):
            im=QImage(50+n,100+n,QImage.Format.Format_RGB32)
            im.fill(0x235633)
            self.assertTrue(im.save(str(self.left/f'photo{n:02}.png')))
        self.win.refresh()
        QTest.qWait(250)
        self.win.toggle_mixed()
        QTest.qWait(660)
        model=self.p.model
        self.assertEqual(len(model.rows),18)
        bar=self.p.tree.verticalScrollBar()
        bar.setValue(bar.maximum())
        QTest.qWait(550)
        self.assertEqual([x.name for x in model.rows],[f'photo{n:02}.png' for n in range(26)])
        self.win.toggle_mixed()
        self.assertEqual(len(model.rows),29)
        self.win.toggle_mixed()
        QTest.qWait(240)
        rail=self.p.rail
        hits=dict((n,tile.center()) for tile,n in rail.hit)
        QTest.mousePress(rail,Mouse.LeftButton,pos=hits[0])
        QTest.mouseMove(rail,hits[2],20)
        QTest.mouseRelease(rail,Mouse.LeftButton,pos=hits[2])
        self.assertEqual(len(self.p.selected()),3)
        key(K.Key_A,M.ControlModifier)
        QTest.qWait(350)
        self.assertEqual(len(self.p.selected()),26)
        self.assertIn("26 SELECTED",self.p.info.text())

    def test_places_inventory(self):
        from places import linux_devices
        entries=list(linux_devices({'blockdevices':[{'children':[
            {'path':'/dev/vda1','type':'part','fstype':'ext4','mountpoints':['/mnt/Test']},
            {'path':'/dev/vda2','type':'part','fstype':'ntfs','label':'Test2','mountpoints':[None]},
            {'path':'/dev/vda3','type':'part','fstype':'swap','mountpoints':[]}
        ]}]}))
        self.assertEqual(entries,[('Test','/dev/vda1',Path('/mnt/Test')),('Mount Test2','/dev/vda2',None)])
        with patch.object(self.win.places.mount,'start') as start,patch('places.shutil.which',return_value='/usr/bin/udisksctl'):
            self.win.places.attach(entries[1][1])
            start.assert_called_once_with('udisksctl',['mount','--block-device','/dev/vda2'])

    def test_repository(self):
        from repository import Repository
        import subprocess
        subprocess.run(['git','init','-q',self.left],check=True)
        self.p.repository()
        self.assertEqual(self.p.repo,self.left)
        sheet=Repository(self.p)
        sheet.show()
        QTest.qWait(300)
        self.assertIn(self.b.name,sheet.output.toPlainText())
        self.assertEqual(self.p.changes[self.a.name],'Untracked')
        sheet.reject()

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

    def test_select_keys(self):
        for name in ['c','d','e','f']:(self.left/name).touch()
        self.win.refresh()
        QTest.qWait(170)
        tree=self.p.tree
        tree.setCurrentIndex(self.p.model.index(0,0))
        def check(*expected):
            self.assertEqual(sorted(i.row() for i in tree.selectionModel().selectedRows()),list(expected))
        key(K.Key_Down)
        check(1)
        key(K.Key_Down,M.ShiftModifier)
        key(K.Key_Down,M.ShiftModifier)
        check(1,2,3)
        key(K.Key_Up,M.ShiftModifier)
        check(1,2)
        key(K.Key_Down,M.ControlModifier)
        check(1,2)
        self.assertEqual(tree.currentIndex().row(),3)
        key(K.Key_Space,M.ControlModifier)
        check(1,2,3)
        key(K.Key_End,M.ControlModifier|M.ShiftModifier)
        check(1,2,3,4,5)
        key(K.Key_Up,M.ControlModifier|M.ShiftModifier)
        check(1,2,3,4)
        key(K.Key_A,M.ControlModifier)
        check(0,1,2,3,4,5)
        key(K.Key_C,M.ControlModifier)
        self.assertEqual(len(local_files(app.clipboard().mimeData())),6)
        key(K.Key_A,M.ControlModifier|M.ShiftModifier)
        check()
        key(K.Key_Home)
        check(0)
        key(K.Key_End,M.ShiftModifier)
        check(0,1,2,3,4,5)

    def test_drag_selection(self):
        for i in range(32):(self.left/f'c{i:02}').touch()
        self.win.refresh()
        QTest.qWait(150)
        tree=self.p.tree
        vp=tree.viewport()
        def point(i):return tree.visualRect(self.p.model.index(i,0)).center()
        def check(*rows):
            self.assertEqual(sorted(i.row() for i in tree.selectionModel().selectedRows()),list(rows))
        QTest.mousePress(vp,Mouse.LeftButton,pos=point(1))
        QTest.mouseMove(vp,point(4),30)
        check(1,2,3,4)
        QTest.mouseMove(vp,point(2),30)
        QTest.mouseRelease(vp,Mouse.LeftButton,pos=point(2))
        check(1,2)
        QTest.mouseClick(vp,Mouse.LeftButton,M.ControlModifier,point(4))
        check(1,2,4)
        QTest.mouseClick(vp,Mouse.LeftButton,M.ShiftModifier,point(2))
        check(2,3,4)
        with patch('shelf.drag') as send:
            QTest.mousePress(vp,Mouse.LeftButton,pos=point(3))
            QTest.mouseMove(vp,point(1),30)
            QTest.mouseRelease(vp,Mouse.LeftButton,pos=point(1))
            self.assertEqual(len(send.call_args.args[1]),3)
        QTest.mousePress(vp,Mouse.LeftButton,pos=point(1))
        end=QPoint(27,vp.height()-2)
        QTest.mouseMove(vp,end,25)
        QTest.qWait(240)
        QTest.mouseRelease(vp,Mouse.LeftButton,pos=end)
        self.assertGreater(tree.verticalScrollBar().value(),0)
        self.assertFalse(tree.edge.isActive())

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
        self.assertIs(self.win.active,self.q)
        key(K.Key_Left,M.ControlModifier)
        self.assertIs(self.win.active,self.p)
        key(K.Key_C,M.ControlModifier|M.AltModifier)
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
