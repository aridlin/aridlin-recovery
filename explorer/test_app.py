"""Isolated keyboard, pointer, window and file tests. Run directly with PyQt6."""
import os
from pathlib import Path
import tempfile
import shutil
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
        self.win.resize(1320,820)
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

    def test_workspace_menus_and_icons(self):
        from app import artwork
        from PyQt6.QtCore import QSize
        for mark in ('folder','git','down','image'):
            for scale in (1,1.5,2,3):
                pix = artwork(mark).pixmap(QSize(20,20),scale)
                self.assertEqual(pix.width(),int(20*scale))
                self.assertEqual(pix.devicePixelRatio(),scale)

        def choose(text):
            menu=app.activePopupWidget()
            action=next(a for a in menu.actions() if a.text().split('\t')[0]==text)
            menu.setActiveAction(action)
            QTest.keyClick(menu,K.Key_Return)

        self.win.resize(1440,900)
        for mode in ('Laptop','Big screen','Auto','Laptop'):
            QTimer.singleShot(60,lambda:choose(mode))
            self.win.layout_menu()
            self.assertEqual(self.win.mode,mode)
            self.assertEqual(self.win.sidebar.isVisible(),mode!='Laptop')
        QTimer.singleShot(60,lambda:choose('Copy'))
        self.win.menu(None)
        self.assertEqual(local_files(app.clipboard().mimeData()),[self.a])

    @unittest.skipUnless(shutil.which('nvim'),'Requires Neovim')
    def test_embedded_editor(self):
        key(K.Key_F4)
        editor = self.win.editor
        self.assertEqual(editor.window(),self.win)
        from app import Key
        buttons = editor.findChildren(Key)
        self.assertEqual(len(buttons),4)
        for size in (568,1280):
            self.win.resize(size,620)
            QTest.qWait(30)
            for btn in buttons:
                self.assertTrue(editor.rect().contains(btn.geometry()))
                self.assertFalse(any(btn.geometry().intersects(other.geometry())
                                     for other in buttons if other is not btn))
        grid = editor.grid
        def screen():
            return '\n'.join(''.join(c for c,h in row) for row in grid.cells)
        for _ in range(60):
            if grid.ready and 'First' in screen():break
            QTest.qWait(50)
        self.assertIn('First',screen())
        QTest.keyClicks(grid,'A(')
        QTest.qWait(100)
        self.assertIn('First()',screen())
        key(K.Key_S,M.ControlModifier)
        QTest.qWait(100)
        self.assertEqual(self.a.read_text().strip(),'First()')
        QTest.keyClicks(grid,'x')
        key(K.Key_Q,M.ControlModifier)
        QTest.qWait(80)
        self.assertIn('Save changes',screen())
        key(K.Key_Escape)
        QTest.qWait(60)
        self.assertTrue(self.win.editor)
        editor.send('<Esc>:q!<CR>')
        for _ in range(60):
            if not self.win.editor:break
            QTest.qWait(50)
        self.assertIsNone(self.win.editor)
        self.assertEqual(self.p.selected(),[self.a])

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
        self.assertEqual(self.p.tree.rowHeight(self.p.model.index(0,0)),53)
        self.assertTrue(any(Thumbnails.shared().folder.glob('*.png')))
        key(K.Key_I,M.ControlModifier|M.ShiftModifier)
        self.assertEqual(self.p.model.rowCount(),2)
        self.assertFalse(self.p.rail.hit)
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

    def test_ctrl_w_keeps_last_tab(self):
        w,p,q=self.win,self.p,self.q
        w.set_layout('Laptop')
        w.resize(1280,660)
        QTest.qWait(70)
        q.tabs.open(self.left)
        key(K.Key_1,M.ControlModifier)
        key(K.Key_W,M.ControlModifier)
        self.assertIn(w,Explorer.windows)
        self.assertEqual((p.tabs.count(),q.tabs.count()),(1,2))
        self.assertEqual(p.selected(),[self.a])
        QTest.mouseClick(p.strip,Mouse.MiddleButton,pos=QPoint(p.strip.width()-30,18))
        self.assertTrue(w.mixed)
        key(K.Key_W,M.ControlModifier)
        self.assertFalse(w.mixed)
        self.assertTrue(q.isVisible())
        self.assertEqual(p.selected(),[self.a])
        w.resize(800,500)
        QTest.qWait(60)
        key(K.Key_F6)
        self.assertTrue(p.isHidden())
        key(K.Key_W,M.ControlModifier)
        key(K.Key_W,M.ControlModifier)
        self.assertEqual(q.tabs.count(),1)
        self.assertTrue(w.isVisible())
        self.assertEqual(q.cwd,self.right)
        key(K.Key_T,M.ControlModifier|M.ShiftModifier)
        self.assertEqual(q.cwd,self.left)

    def test_ctrl_w_restores_mixed_tab(self):
        w,p=self.win,self.p
        w.set_layout('Laptop')
        key(K.Key_M,M.ControlModifier)
        key(K.Key_T,M.ControlModifier)
        self.assertFalse(w.mixed)
        key(K.Key_W,M.ControlModifier)
        self.assertTrue(w.mixed)
        self.assertEqual(p.tabs.count(),1)
        key(K.Key_W,M.ControlModifier)
        self.assertFalse(w.mixed)
        self.assertTrue(w.isVisible())
        w.detach()
        peer=w.partner
        peer.activateWindow()
        QTest.qWait(80)
        QTest.keyClick(peer.active.tree,K.Key_W,M.ControlModifier)
        QTest.qWait(50)
        self.assertIs(w.partner,peer)
        self.assertTrue(peer.isVisible())
        peer.close()
        self.assertIsNone(w.partner)

    def test_laptop_workspace(self):
        w=self.win
        w.set_layout('Laptop')
        for width,height,rows in ((1366,720,14),(1280,660,12),(1024,580,10),(800,500,7),(568,432,5)):
            w.resize(width,height)
            QTest.qWait(70)
            self.assertTrue(w.laptop)
            self.assertEqual(self.q.isVisible(),width>=890)
            self.assertTrue(self.p.isVisible())
            self.assertEqual(self.p.strip.height(),38)
            self.assertGreaterEqual(self.p.tree.viewport().height()//self.p.tree.rowHeight(self.p.model.index(0,0)),rows)
            for button in w.tools+w.bottom:
                self.assertTrue(button.isVisible())
                self.assertTrue(w.browser.rect().contains(button.geometry()))
                self.assertFalse(button.geometry().intersects(w.split.geometry()))
        key(K.Key_F6)
        self.assertIs(w.active,self.q)
        self.assertTrue(self.q.isVisible())
        self.assertTrue(self.p.isHidden())
        key(K.Key_1,M.ControlModifier)
        self.assertIs(w.active,self.p)
        w.resize(1280,720)
        QTest.qWait(70)
        QTest.mouseClick(w.focus_key,Mouse.LeftButton)
        self.assertTrue(self.q.isHidden())
        key(K.Key_F6)
        self.assertTrue(self.q.isVisible())
        self.assertTrue(self.p.isHidden())
        key(K.Key_Backslash,M.ControlModifier)
        self.assertTrue(self.p.isVisible() and self.q.isVisible())
        self.assertEqual(self.p.selected(),[self.a])
        w.resize(1440,900)
        w.set_layout('Big screen')
        QTest.qWait(60)
        self.assertFalse(self.p.compact)
        self.assertEqual(self.p.strip.height(),68)
        self.assertEqual(self.p.tree.rowHeight(self.p.model.index(0,0)),53)
        self.assertTrue(w.sidebar.isVisible())

    def test_mixed_pages_and_layout(self):
        from preview import arrange
        from PyQt6.QtCore import QSize
        for width in (160,330,430,700,1100):
            sizes=[QSize(w,h) for w,h in [(1,480),(132,77),(320,320),(80,200),(480,10),(220,330),(24,24)]]
            boxes=[]
            for rect,_,_ in arrange(width,420,[(n*53+26,s) for n,s in enumerate(sizes)]):
                self.assertTrue(rect.isValid() and rect.right()<width and rect.top()>=0 and rect.bottom()<420)
                self.assertFalse(any(rect.intersects(b) for b in boxes))
                boxes.append(rect)
            self.assertEqual(len(boxes),len(sizes))
            self.assertGreater(len({b.height() for b in boxes}),2)
        (self.left/'bad.png').write_text('bad')
        (self.left/'Archive').mkdir()
        for n in range(26):
            im=QImage(50+n,100+n,QImage.Format.Format_RGB32)
            im.fill(0x235633)
            self.assertTrue(im.save(str(self.left/f'photo{n:02}.png')))
        self.win.set_layout('Laptop')
        self.win.resize(1280,660)
        self.win.refresh()
        QTest.qWait(300)
        p=self.p
        model=p.model
        before=[x.name for x in model.rows]
        self.assertEqual(len(before),30)
        height=p.tree.rowHeight(model.index(0,0))
        self.win.toggle_mixed()
        QTest.qWait(600)
        self.assertEqual([x.name for x in model.rows],before)
        self.assertEqual(p.tree.rowHeight(model.index(0,0)),height)
        def onscreen():
            return [n for n,r in enumerate(model.rows) if r.name.startswith('photo') and
                    p.tree.visualRect(model.index(n,0)).intersects(p.tree.viewport().rect())]
        rail=p.rail
        first=onscreen()
        self.assertGreater(len(first),3)
        self.assertEqual([n for _,n in rail.hit],first)
        self.assertLessEqual(len(rail.visible_keys),len(first)+1)
        bar=p.tree.verticalScrollBar()
        from PyQt6.QtCore import QPointF
        from PyQt6.QtGui import QWheelEvent
        wheel=QWheelEvent(QPointF(80,100),QPointF(80,100),QPoint(),QPoint(0,-120),
                          Mouse.NoButton,M.NoModifier,Qt.ScrollPhase.NoScrollPhase,False)
        app.sendEvent(rail,wheel)
        QTest.qWait(170)
        self.assertGreater(bar.value(),0)
        self.assertEqual([n for _,n in rail.hit],onscreen())
        bar.setValue(bar.maximum())
        QTest.qWait(550)
        last=onscreen()
        self.assertTrue(set(first).isdisjoint(last))
        self.assertEqual([n for _,n in rail.hit],last)
        hits=[tile.center() for tile,_ in rail.hit]
        QTest.mousePress(rail,Mouse.LeftButton,pos=hits[0])
        QTest.mouseMove(rail,hits[2],20)
        QTest.mouseRelease(rail,Mouse.LeftButton,pos=hits[2])
        self.assertEqual(len(p.selected()),3)
        key(K.Key_A,M.ControlModifier)
        self.assertEqual(len(p.selected()),30)
        self.assertIn("30 SELECTED",p.info.text())
        key(K.Key_I,M.ControlModifier|M.ShiftModifier)
        self.assertFalse(rail.hit)
        self.assertEqual(len(p.selected()),30)
        self.assertEqual([r.name for r in model.rows],before)
        self.win.toggle_mixed()
        self.assertEqual(len(p.selected()),30)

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
        # A filesystem notification and the subsequent directory scan are asynchronous.
        for _ in range(60):
            if self.q.model.index(str(item)).isValid():break
            QTest.qWait(25)
        self.assertTrue(self.q.model.index(str(item)).isValid())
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


class TestUpdates(unittest.TestCase):
    def test_select_latest_files(self):
        import updates as u
        def release(v,asset=u.ASSET,**fields):
            tag='files-v'+v
            return dict(tag_name=tag,assets=[dict(name=asset,size=5,digest='sha256:'+'1'*64,
                browser_download_url=f'https://github.com/{u.REPO}/releases/download/{tag}/{asset}')],**fields)
        feed=[release('1.0.1',draft=True),release('1.0.0',prerelease=True),
              release('0.4.0','Aridlin-Files-Android.apk'),release('0.3.10'),
              release('0.3.9'),release('0.4.1-rc1'),dict(tag_name='v0.5.0')]
        self.assertEqual(u.select(feed,'0.3.2')[0],'0.3.10')
        self.assertIsNone(u.select(feed,'0.3.10'))
        feed[3]['assets'][0]['digest']=None
        self.assertIsNone(u.select(feed,'0.3.9'))

    def test_reject_bad_update(self):
        import io,updates as u,zipfile
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp)
            with patch('updates.fetch',return_value=io.BytesIO(b'fake')):
                with self.assertRaises(ValueError):
                    u.stage(root,('1.0.0','url','0'*64,4))
            self.assertIsNone(u.current(root))
            with zipfile.ZipFile(root/'zip','w') as archive:
                archive.writestr('Aridlin-Files/../leak','bad')
            with self.assertRaises(ValueError):
                u.unpack(root/'zip',root/'payload',True)
            self.assertFalse((root/'leak').exists())

    def test_stage_and_redirect(self):
        import io,hashlib,tarfile,zipfile,updates as u
        data=io.BytesIO()
        with (zipfile.ZipFile(data,'w') if u.WINDOWS else tarfile.open(fileobj=data,mode='w:gz')) as archive:
            for file in ('explorer/app.py',u.RUNTIME):
                name=u.APP+'/'+file
                if u.WINDOWS:
                    archive.writestr(name,b'x')
                else:
                    entry=tarfile.TarInfo(name)
                    entry.size=1
                    archive.addfile(entry,io.BytesIO(b'x'))
        raw=data.getvalue()
        with tempfile.TemporaryDirectory() as tmp, patch('updates.fetch',return_value=io.BytesIO(raw)):
            root=Path(tmp)
            u.stage(root,('5.1.2','url',hashlib.sha256(raw).hexdigest(),len(raw)))
            target=u.current(root)
            self.assertEqual(target,root/'.updates/5.1.2')
            self.assertEqual(u.base(target),root)
            (target/u.RUNTIME).unlink()
            self.assertIsNone(u.current(root))


if __name__ == '__main__':
    unittest.main()
