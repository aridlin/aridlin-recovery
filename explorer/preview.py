"""Linked mixed view and keyboard quick look for a single file pane."""
from pathlib import Path
from PyQt6.QtCore import QDateTime, QEvent, QPoint, QProcess, QRect, QSize, Qt, QTimer
from PyQt6.QtGui import QColor, QImage, QPainter, QPen, QPixmap
from PyQt6.QtWidgets import (QHBoxLayout, QLabel, QPlainTextEdit, QStyledItemDelegate,
                             QVBoxLayout, QWidget, QStyle)
from components import label
from directory import readable
from instruments import Key, font, bg, cream, dark, line, mint, leaf
from media import FFMPEG, MOVIE, Thumbnails, kind, video_args
from pressdialog import PressDialog

ALIGN=Qt.AlignmentFlag
CENTRE=ALIGN.AlignCenter
MIDDLE=ALIGN.AlignVCenter|ALIGN.AlignLeft


def task(pane,n,extent=480):
    r=pane.model.rows[n]
    return (pane.cwd/r.name,r.modified,r.size,extent)


def caption(r):
    date=QDateTime.fromMSecsSinceEpoch(r.modified//1000000).toString('dd MMM yy   HH:mm')
    return date+'    /    '+('FOLDER' if r.folder else readable(r.size))


class LinkedRow(QStyledItemDelegate):
    def __init__(self,rail):
        super().__init__(rail)
        self.rail=rail

    def sizeHint(self,option,index):
        return QSize(100,self.rail.pitch())

    def paint(self,p,option,index):
        if index.column()!=0:return
        r=self.rail.pane.model.rows[index.row()]
        box=option.rect
        p.save()
        selected=bool(option.state & QStyle.StateFlag.State_Selected)
        hover=bool(option.state & QStyle.StateFlag.State_MouseOver)
        p.fillRect(box,QColor('#155835' if selected else dark if hover else '#062416'))
        p.fillRect(box.x(),box.bottom(),box.width(),1,QColor(line))
        if selected:
            p.fillRect(box.x(),box.y()+4,3,box.height()-8,QColor(leaf))
        y=box.center().y()
        x=box.x()+10
        p.setFont(font(11,True))
        p.setPen(QColor(leaf if selected else mint))
        p.drawText(x,y+4,f'{index.row()+1:02}')
        x+=max(30,p.fontMetrics().horizontalAdvance(str(index.row()+1))+9)
        self.rail.pane.model.icons[r.folder].paint(p,x,y-10,20,20)
        x+=30
        available=max(10,box.right()-x-18)
        p.setFont(font(14,True))
        p.setPen(QColor(leaf if selected else cream))
        p.drawText(x,y-3,p.fontMetrics().elidedText(r.name,Qt.TextElideMode.ElideMiddle,available))
        p.setPen(QColor(mint))
        p.setFont(font(11))
        p.drawText(x,y+16,p.fontMetrics().elidedText(caption(r),Qt.TextElideMode.ElideRight,available))
        if not r.folder:
            p.fillRect(box.right()-5,y-2,6,5,QColor(leaf if selected else mint))
        p.restore()


class Rail(QWidget):
    def __init__(self,pane):
        super().__init__()
        self.pane=pane
        self.setAccessibleName('Linked thumbnails')
        self.setToolTip('Click the heading to cycle all files, videos and images    Ctrl+Shift+I')
        self.original=pane.tree.itemDelegate()
        self.linked=LinkedRow(self)
        self.cache=Thumbnails.shared()
        self.cache.ready.connect(self.receive)
        self.visible_keys=set()
        self.hit=[]
        self.delay=QTimer(self)
        self.delay.setSingleShot(True)
        self.delay.timeout.connect(self.update)
        self.hide()
        pane.tree.verticalScrollBar().valueChanged.connect(self.scrolled)
        pane.tree.selectionModel().selectionChanged.connect(self.update_view)
        pane.model.updated.connect(self.update_view)
        self.setMouseTracking(True)

    def update_view(self):
        if self.isVisible():
            self.update()

    def columns(self):
        return 2 if self.pane.width()>=900 else 1

    def pitch(self):
        return 86 if self.columns()==2 else 124

    def mode(self,show):
        tree=self.pane.tree
        if not show and self.pane.model.media:
            self.pane.model.media=0
            self.pane.model.reset_rows(self.pane.model.all,True)
        tree.setItemDelegate(self.linked if show else self.original)
        tree.setVerticalScrollMode(tree.ScrollMode.ScrollPerPixel if show else tree.ScrollMode.ScrollPerItem)
        self.setVisible(show)
        self.pane.columns()
        tree.doItemsLayout()
        if tree.currentIndex().isValid():
            tree.scrollTo(tree.currentIndex())

    def scrolled(self):
        if self.isVisible():
            self.delay.start(65)
            self.update()

    def receive(self,key):
        if key in self.visible_keys and self.isVisible():
            self.update()

    def paintEvent(self,event):
        pane=self.pane
        tree=pane.tree
        view=tree.viewport()
        start=view.geometry().top()+tree.y()-self.y()
        w=self.width()
        p=QPainter(self)
        p.fillRect(self.rect(),QColor(bg))
        p.setFont(font(12,True))
        p.setPen(QColor(leaf))
        title=('MIXED','VIDEOS','IMAGES')[pane.model.media]
        p.drawText(QRect(22,0,w-32,start),MIDDLE,title+'    /    '+str(len(pane.model.rows))+' ITEMS')
        p.fillRect(22,start-3,w-25,1,QColor(line))
        for x in range(max(w-65,20),w-8,6):
            p.drawLine(x,11,x-7,22)
        p.setClipRect(0,start,w,view.height())
        self.hit=[]
        self.visible_keys.clear()
        ix=tree.indexAt(QPoint(2,1))
        if ix.isValid():
            columns=self.columns()
            span=(w-32)//columns
            first=ix.row()
            count=view.height()//self.pitch()+4
            for n in range(first,min(len(pane.model.rows),first+count)):
                index=pane.model.index(n,0)
                rect=tree.visualRect(index)
                r=pane.model.rows[n]
                if r.folder or not rect.isValid() or rect.y()>=view.height():
                    continue
                chosen=tree.selectionModel().isSelected(index)
                y=rect.y()+start
                h=rect.height()
                centre=y+h//2
                col=n%columns
                x=24+col*span
                top=y-col*h
                tile=QRect(x,top+6,span-8,h*columns-14)
                color=QColor(leaf if chosen else '#458958')
                p.setPen(QPen(color,2 if chosen else 1))
                if col:
                    bottom=top+2*h-2
                    p.drawPolyline(QPoint(0,centre),QPoint(7,centre),QPoint(17,centre+10),
                        QPoint(17,bottom-5),QPoint(22,bottom),QPoint(x+10,bottom),
                        QPoint(x+15,bottom-5),QPoint(x+15,tile.bottom()))
                else:
                    p.drawPolyline(QPoint(0,centre),QPoint(9,centre),QPoint(15,centre+6),QPoint(x,centre+6))
                p.fillRect(0,centre-2,4,5,color)
                key=task(pane,n)
                self.visible_keys.add(key)
                value=self.cache.memory.get(key) if self.delay.isActive() else self.cache.request(key)
                self.card(p,tile,n,r,value,color,chosen)
                self.hit.append((tile,n))
        p.end()

    def card(self,p,box,n,row,value,color,chosen):
        p.save()
        p.fillRect(box,QColor(dark))
        p.setClipRect(box.adjusted(2,2,-2,-2),Qt.ClipOperation.IntersectClip)
        if value and not value[0].isNull():
            image=value[0]
            p.setRenderHint(QPainter.RenderHint.SmoothPixmapTransform)
            size=image.size().scaled(box.size(),Qt.AspectRatioMode.KeepAspectRatio)
            target=QRect(QPoint(),size)
            target.moveCenter(box.center())
            p.drawImage(target,image)
        elif value:
            text=value[1]
            p.setFont(font(11 if text else 14,not text))
            p.setPen(QColor(cream if text else mint))
            p.drawText(box.adjusted(12,27,-10,-6),int(ALIGN.AlignTop|ALIGN.AlignLeft)|int(Qt.TextFlag.TextWrapAnywhere),
                       text[:420] if text else row.name)
        else:
            p.setPen(QColor(line))
            for x in range(box.x(),box.right(),8):
                p.drawLine(x,box.bottom(),x+64,box.bottom()-64)
        p.setFont(font(11,True))
        ext=Path(row.name).suffix[1:8].upper()
        tag=f' {n+1:02} / {ext or "FILE"} '
        badge=QRect(box.x()+2,box.y()+2,p.fontMetrics().horizontalAdvance(tag)+5,19)
        p.fillRect(badge,QColor(leaf if chosen else bg))
        p.setPen(QColor(bg if chosen else leaf))
        p.drawText(badge,CENTRE,tag)
        p.restore()
        p.setPen(QPen(color,2 if chosen else 1))
        p.drawRect(box)
        p.fillRect(box.right()-17,box.top(),18,3,color)

    def at(self,event):
        return next((n for rect,n in self.hit if rect.contains(event.position().toPoint())
                     and n<len(self.pane.model.rows)),None)

    def mouseMoveEvent(self,event):
        active=event.position().y()<self.pane.tree.viewport().geometry().top() or self.at(event) is not None
        self.setCursor(Qt.CursorShape.PointingHandCursor if active else Qt.CursorShape.ArrowCursor)

    def mousePressEvent(self,event):
        if event.position().y()<self.pane.tree.viewport().geometry().top():
            self.pane.owner.cycle_media()
            return
        n=self.at(event)
        if n is not None:
            self.pane.tree.setFocus()
            self.pane.tree.setCurrentIndex(self.pane.model.index(n,0))

    def mouseDoubleClickEvent(self,event):
        if self.at(event) is not None:
            self.mousePressEvent(event)
            self.pane.owner.preview()

    def wheelEvent(self,event):
        bar=self.pane.tree.verticalScrollBar()
        delta=event.pixelDelta().y() or int(event.angleDelta().y()*self.pitch()/120)
        bar.setValue(bar.value()-delta)
        event.accept()


class QuickLook(PressDialog):
    def __init__(self,pane):
        super().__init__(pane.owner)
        self.setWindowTitle('Quick preview')
        self.pane=pane
        self.cache=Thumbnails.shared()
        self.cache.ready.connect(self.receive)
        self.key=None
        self.player=None
        self.resize(min(1024,pane.owner.width()-20),min(740,pane.owner.height()-20))
        layout=QVBoxLayout(self)
        layout.setContentsMargins(25,24,27,22)
        self.name=label('',19,cream,True)
        self.name.setTextFormat(Qt.TextFormat.PlainText)
        layout.addWidget(self.name)
        self.meta=label('',12,mint)
        layout.addWidget(self.meta)
        self.picture=QLabel()
        self.picture.setAlignment(CENTRE)
        self.picture.setStyleSheet('background:#031c10;border:1px solid #216c41')
        self.picture.setMinimumSize(1,1)
        self.picture.setSizePolicy(self.picture.sizePolicy().Policy.Ignored,self.picture.sizePolicy().Policy.Ignored)
        layout.addWidget(self.picture,1)
        self.text=QPlainTextEdit()
        self.text.setReadOnly(True)
        self.text.setFont(font(15))
        self.text.setStyleSheet('background:#062416;border:1px solid #216c41;padding:14px')
        self.text.hide()
        layout.addWidget(self.text,1)
        actions=QHBoxLayout()
        for title,symbol,fn in [('PREVIOUS','back',lambda:self.step(-1)),('NEXT','open',lambda:self.step(1)),
            ('OPEN','open',self.launch),('CLOSE','close',self.reject)]:
            actions.addWidget(Key(title,fn,symbol,mini=True))
        layout.addLayout(actions)
        self.finished.connect(self.stop)
        self.load()

    def keyPressEvent(self,event):
        k=event.key()
        if k in (Qt.Key.Key_Space,Qt.Key.Key_Escape):
            self.reject()
        elif k in (Qt.Key.Key_Left,Qt.Key.Key_K):
            self.step(-1)
        elif k in (Qt.Key.Key_Right,Qt.Key.Key_J):
            self.step(1)
        else:
            super().keyPressEvent(event)

    def eventFilter(self,obj,event):
        if event.type()==QEvent.Type.KeyPress and event.key() in (
                Qt.Key.Key_Left,Qt.Key.Key_Right,Qt.Key.Key_J,Qt.Key.Key_K,Qt.Key.Key_Space,Qt.Key.Key_Escape):
            self.keyPressEvent(event)
            return True
        return super().eventFilter(obj,event)

    def showEvent(self,event):
        super().showEvent(event)
        for widget in self.findChildren(QWidget):
            widget.installEventFilter(self)

    def launch(self):
        path=self.key[0]
        self.accept()
        self.pane.owner.open(path)

    def step(self,delta):
        n=self.pane.tree.currentIndex().row()+delta
        rows=self.pane.model.rows
        while 0<=n<len(rows) and rows[n].folder:
            n+=delta
        if 0<=n<len(rows):
            self.pane.tree.setCurrentIndex(self.pane.model.index(n,0))
            self.load()

    def load(self):
        self.stop()
        n=self.pane.tree.currentIndex().row()
        r=self.pane.model.rows[n]
        self.key=task(self.pane,n,1440)
        self.name.setText(self.name.fontMetrics().elidedText(r.name,Qt.TextElideMode.ElideMiddle,self.width()-60))
        self.meta.setText(caption(r))
        self.text.hide()
        self.picture.show()
        self.picture.setText('READING…')
        if self.cache.request(self.key):
            self.receive(self.key)
        if kind(self.key[0]) in MOVIE and FFMPEG:
            self.play()

    def receive(self,key):
        if self.key!=key or self.player and self.frames:
            return
        img,text=self.cache.memory[key]
        if not img.isNull():
            self.show_image(img)
        elif text:
            self.picture.hide()
            self.text.show()
            self.text.setPlainText(text)
        else:
            self.picture.setText('No preview available')

    def show_image(self,img):
        size=QSize(max(1,self.width()-58),max(1,self.height()-154))
        self.picture.setPixmap(QPixmap.fromImage(img).scaled(size,Qt.AspectRatioMode.KeepAspectRatio,
            Qt.TransformationMode.SmoothTransformation))

    def play(self):
        self.frames=0
        self.buffer=bytearray()
        self.player=QProcess(self)
        args=video_args(self.key[0])
        args.insert(args.index('-i'),'-re')
        args+=['-vf','fps=20,scale=800:450:force_original_aspect_ratio=decrease,pad=800:450:(ow-iw)/2:(oh-ih)/2',
               '-pix_fmt','rgb24','-f','rawvideo','pipe:1']
        self.player.readyReadStandardOutput.connect(self.frame)
        self.player.setStandardErrorFile(QProcess.nullDevice())
        self.player.start(args[0],args[1:])

    def frame(self):
        if not self.player or self.sender()!=self.player:return
        self.buffer.extend(self.player.readAllStandardOutput().data())
        length=800*450*3
        count=len(self.buffer)//length
        if count:
            frame=bytes(self.buffer[(count-1)*length:count*length])
            del self.buffer[:count*length]
            self.frames+=count
            self.show_image(QImage(frame,800,450,800*3,QImage.Format.Format_RGB888))

    def stop(self):
        if self.player:
            self.player.kill()
            self.player.waitForFinished(300)
            self.player.deleteLater()
            self.player=None
