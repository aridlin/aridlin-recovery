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


def arrange(width, sizes):
    """Fit one or two previews at a time, keeping source order and aspect."""
    cells=[]
    room=max(100,width-46)
    n=0
    while n<len(sizes):
        a=sizes[n]
        ratio=a.width()/a.height()
        b=sizes[n+1] if n+1<len(sizes) else None
        paired=b is not None and room>=352 and (room-15)/(ratio+b.width()/b.height())>=100
        if not paired:
            bounds=QSize(room,min(253,max(120,round(room*.54))))
            size=a.scaled(bounds,Qt.AspectRatioMode.KeepAspectRatio).expandedTo(QSize(1,1))
            if a.width()<size.width():
                size=a
            gap=room-size.width()
            x=32+round(gap*(.22 if n%2==0 else .70))
            height=max(88,size.height()+22)
            cells.append((height,QRect(x,(height-size.height())//2,size.width(),size.height()),False))
            n+=1
            continue
        # The narrower image can sit higher or lower in the same band. Leave
        # an uninterrupted return path for the connector to the far image.
        r2=b.width()/b.height()
        w1=round((room-16)*ratio/(ratio+r2))
        w2=room-16-w1
        limit=min(244,round(room*.50))
        def fit(size,w):
            bounds=QSize(min(size.width(),max(1,w)),min(size.height(),limit))
            return size.scaled(bounds,Qt.AspectRatioMode.KeepAspectRatio).expandedTo(QSize(1,1))
        w1=max(1,w1)
        w2=max(1,w2)
        s1=fit(a,w1)
        s2=fit(b,w2)
        # Reclaim the space left by a small icon or a tall portrait.
        if s1.width()<w1:
            s2=fit(b,room-s1.width()-16)
        elif s2.width()<w2:
            s1=fit(a,room-s2.width()-16)
        slack=max(0,room-s1.width()-s2.width()-16)
        x1=32+slack//4
        x2=x1+s1.width()+16+slack//3
        shift=12+round(18*abs(ratio-r2)/(ratio+r2))
        height=max(154,s1.height()+shift+24,s2.height()+shift+22)
        top=height//2
        y1=max(6,(top-s1.height())//2+top//3)
        y2=min(height-s2.height()-8,top+(top-s2.height())//2)
        cells.append((top,QRect(x1,y1,s1.width(),s1.height()),False))
        cells.append((height-top,QRect(x2,y2-top,s2.width(),s2.height()),True))
        n+=2
    return cells


class Details(QStyledItemDelegate):
    def __init__(self,pane):
        super().__init__(pane.tree)
        self.pane=pane

    def sizeHint(self,option,index):
        return QSize(95,53)

    def paint(self,p,option,index):
        row=self.pane.model.rows[index.row()]
        box=option.rect
        col=index.column()
        active=bool(option.state & QStyle.StateFlag.State_Selected)
        hover=bool(option.state & QStyle.StateFlag.State_MouseOver)
        p.save()
        p.setClipRect(box)
        p.fillRect(box,QColor('#155835' if active else dark if hover else '#062416'))
        p.fillRect(box.x(),box.bottom(),box.width(),1,QColor(leaf if active else '#13402a'))
        x=box.x()+8
        y=box.center().y()
        if col==0:
            if active:
                p.fillRect(box.x(),y-16,3,32,QColor(leaf))
            art=index.data(Qt.ItemDataRole.DecorationRole)
            if isinstance(art,QImage):
                p.drawImage(x,y-10,art)
            else:
                art.paint(p,x,y-10,20,20)
            x+=30
            name=row.name
            meta=[]
            change=getattr(self.pane,"changes",{}).get(row.name)
            if change:meta.append(change.upper())
            if self.pane.tree.isColumnHidden(2):
                meta.append(row.kind)
            if self.pane.tree.isColumnHidden(1) and not row.folder:
                meta.append(readable(row.size))
            if self.pane.tree.isColumnHidden(3):
                meta.append(QDateTime.fromMSecsSinceEpoch(row.modified//1000000).toString('dd MMM yy  HH:mm'))
            if box.width()>320:
                meta.append(row.access)
            subtitle='   /   '.join(meta)
        elif col==1:
            name='—' if row.folder else readable(row.size)
            subtitle='' if row.folder else f'{row.size:,} B'
        elif col==2:
            name=row.kind
            subtitle=''
        else:
            date=QDateTime.fromMSecsSinceEpoch(row.modified//1000000)
            name,subtitle=date.toString('dd MMM yyyy'),date.toString('HH:mm:ss')
        width=max(0,box.right()-x-4)
        p.setPen(QColor(leaf if active else cream))
        p.setFont(font(14 if not col else 12,not col))
        p.drawText(x,y-2 if subtitle else y+5,p.fontMetrics().elidedText(name,Qt.TextElideMode.ElideMiddle,width))
        if subtitle:
            p.setPen(QColor(mint))
            p.setFont(font(11))
            p.drawText(x,y+15,p.fontMetrics().elidedText(subtitle,Qt.TextElideMode.ElideRight,width))
        p.restore()


class LinkedRow(QStyledItemDelegate):
    def __init__(self,rail):
        super().__init__(rail)
        self.rail=rail

    def sizeHint(self,option,index):
        return QSize(100,self.rail.cells[index.row()][0] if index.row()<len(self.rail.cells) else 82)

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
        self.drag_origin=None
        self.setAccessibleName('Linked thumbnails')
        self.setToolTip('Click the heading to cycle previews, videos and images    Ctrl+Shift+I')
        self.cells=[]
        self.original=Details(pane)
        pane.tree.setItemDelegate(self.original)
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
        pane.model.updated.connect(self.reflow)
        pane.tree.verticalScrollBar().rangeChanged.connect(self.more_if_near_end)
        self.setMouseTracking(True)

    def update_view(self):
        if self.isVisible():
            self.update()

    def reflow(self):
        model=self.pane.model
        if not model.mixed:
            return
        self.hit=[]
        self.cells=arrange(self.width(),[model.sizes[r] for r in model.rows])
        self.pane.tree.doItemsLayout()
        self.update()

    def resizeEvent(self,event):
        self.reflow()

    def mode(self,show):
        tree=self.pane.tree
        if show:
            self.pane.model.set_mixed(True)
        tree.setUniformRowHeights(not show)
        tree.setItemDelegate(self.linked if show else self.original)
        tree.setVerticalScrollMode(tree.ScrollMode.ScrollPerPixel if show else tree.ScrollMode.ScrollPerItem)
        self.setVisible(show)
        self.pane.columns()
        if not show:
            self.pane.model.set_mixed(False)
        tree.doItemsLayout()
        if tree.currentIndex().isValid():
            tree.scrollTo(tree.currentIndex())

    def scrolled(self):
        if self.isVisible():
            self.delay.start(60)
            self.update()
            self.more_if_near_end()

    def more_if_near_end(self):
        bar=self.pane.tree.verticalScrollBar()
        if self.isVisible() and bar.maximum()-bar.value()<self.height()*1.5:
            self.pane.model.extend()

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
        model=pane.model
        title=('MIXED','VIDEOS','IMAGES')[model.media]
        suffix='+' if model.has_more else ''
        p.drawText(QRect(22,0,w-32,start),MIDDLE,f'{title}    /    {len(model.rows)}{suffix}')
        p.fillRect(22,start-3,w-25,1,QColor(line))
        for x in range(max(w-65,20),w-8,6):
            p.drawLine(x,11,x-7,22)
        p.setClipRect(0,start,w,view.height())
        self.hit=[]
        self.visible_keys.clear()
        if not model.rows:
            p.setPen(QColor(mint))
            p.drawText(self.rect(),CENTRE,'READING…' if model.token or model.has_more else 'NO THUMBNAILS')
        ix=tree.indexAt(QPoint(2,1))
        if ix.isValid():
            for n in range(max(0,ix.row()-1),min(len(model.rows),len(self.cells))):
                index=model.index(n,0)
                rect=tree.visualRect(index)
                if rect.y()>view.height()+160:
                    break
                y=rect.y()+start
                _,offset,far=self.cells[n]
                tile=offset.translated(0,y)
                if not rect.isValid() or tile.bottom()<start or tile.top()>=start+view.height():
                    continue
                key=task(pane,n)
                self.visible_keys.add(key)
                value=self.cache.memory.get(key) if self.delay.isActive() else self.cache.request(key)
                if not value or value[0].isNull():
                    continue
                chosen=tree.selectionModel().isSelected(index)
                color=QColor(leaf if chosen else '#57976b')
                p.setPen(QPen(color,2 if chosen else 1))
                centre=y+rect.height()//2
                x=tile.left()
                if far:
                    low=y+rect.height()-4
                    target=tile.left()+min(17,tile.width()//2)
                    p.drawPolyline(QPoint(0,centre),QPoint(9,centre),QPoint(19,centre+10),
                                   QPoint(19,low-6),QPoint(25,low),QPoint(target-4,low),
                                   QPoint(target,low-4),QPoint(target,tile.bottom()))
                else:
                    joint=min(x-10,27)
                    dest=tile.center().y()
                    p.drawPolyline(QPoint(0,centre),QPoint(9,centre),QPoint(joint,dest),QPoint(x,dest))
                p.fillRect(0,centre-2,4,5,color)
                self.card(p,tile,n,model.rows[n],value[0],color,chosen)
                self.hit.append((tile,n))
        p.end()

    def card(self,p,box,n,row,image,color,chosen):
        p.save()
        p.setRenderHint(QPainter.RenderHint.SmoothPixmapTransform)
        p.fillRect(box,QColor(dark))
        p.drawImage(box,image)
        if box.width()>49 and box.height()>32:
            p.setFont(font(11,True))
            ext=row.suffix[:7].upper()
            tag=f' {n+1:02} / {ext} ' if box.width()>110 else f' {n+1:02} '
            badge=QRect(box.x(),box.y(),p.fontMetrics().horizontalAdvance(tag)+5,19)
            p.fillRect(badge,QColor(leaf if chosen else bg))
            p.setPen(QColor(bg if chosen else leaf))
            p.drawText(badge,CENTRE,tag)
        p.setPen(QPen(color,2 if chosen else 1))
        p.drawRect(box)
        p.fillRect(box.right()-min(17,box.width()-1),box.top(),min(18,box.width()),3,color)
        p.restore()

    def at(self,event):
        return next((n for rect,n in self.hit if rect.contains(event.position().toPoint())
                     and n<len(self.pane.model.rows)),None)

    def mouseMoveEvent(self,event):
        if self.drag_origin is not None and event.buttons() & Qt.MouseButton.LeftButton:
            row=self.at(event)
            if row is not None and row!=self.drag_origin:
                self.pane.tree.choose(row,self.drag_mods|Qt.KeyboardModifier.ShiftModifier)
                self.drag_origin=row
        active=event.position().y()<self.pane.tree.viewport().geometry().top() or self.at(event) is not None
        self.setCursor(Qt.CursorShape.PointingHandCursor if active else Qt.CursorShape.ArrowCursor)

    def mouseReleaseEvent(self,event):
        self.drag_origin=None

    def mousePressEvent(self,event):
        self.drag_origin=None
        if event.button()!=Qt.MouseButton.LeftButton:return
        if event.position().y()<self.pane.tree.viewport().geometry().top():
            self.pane.owner.cycle_media()
            return
        n=self.at(event)
        if n is not None:
            self.pane.tree.setFocus()
            self.pane.tree.choose(n,event.modifiers())
            self.drag_origin=n
            self.drag_mods=event.modifiers()

    def mouseDoubleClickEvent(self,event):
        if self.at(event) is not None:
            self.mousePressEvent(event)
            self.pane.owner.preview()

    def wheelEvent(self,event):
        bar=self.pane.tree.verticalScrollBar()
        delta=event.pixelDelta().y() or int(event.angleDelta().y()*92/120)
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


class Properties(PressDialog):
    """Details for one selected file or folder, independent of column visibility."""
    def __init__(self,pane,index):
        super().__init__(pane.owner)
        self.setWindowTitle('Details')
        self.resize(min(710,pane.owner.width()-30),390)
        layout=QVBoxLayout(self)
        layout.setContentsMargins(26,30,26,22)
        row=pane.model.rows[index.row()]
        self.path=pane.cwd/row.name
        layout.addWidget(label('DETAILS     /     '+row.kind[:24],18,leaf))
        date=QDateTime.fromMSecsSinceEpoch(row.modified//1000000)
        lines=[('Name',row.name),('Folder',str(pane.cwd)),
               ('Size',None if row.folder else f'{readable(row.size)}    /    {row.size:,} bytes'),
               ('Modified',date.toString('yyyy-MM-dd HH:mm:ss.zzz')),
               ('Access',row.access),('Git',pane.changes.get(row.name))]
        for name,value in lines:
            if value is None:continue
            bar=QHBoxLayout()
            key=label(name.upper(),12,mint)
            key.setFixedWidth(100)
            bar.addWidget(key)
            text=label('',14,cream)
            text.setTextFormat(Qt.TextFormat.PlainText)
            text.setTextInteractionFlags(Qt.TextInteractionFlag.TextSelectableByMouse)
            text.setText(value)
            text.setToolTip(value)
            text.setMinimumWidth(1)
            text.setWordWrap(True)
            bar.addWidget(text,1)
            layout.addLayout(bar)
        self.media=label('',13,leaf)
        layout.addWidget(self.media)
        layout.addStretch()
        actions=QHBoxLayout()
        actions.addWidget(Key('COPY PATH',self.copy,'copy',mini=True))
        actions.addWidget(Key('CLOSE',self.reject,'close',mini=True))
        layout.addLayout(actions)
        self.probe=QProcess(self)
        from media import IMAGE
        if not row.folder and row.suffix in MOVIE|IMAGE and not self.path.is_symlink():
            self.probe.finished.connect(self.describe)
            self.probe.start('ffprobe',['-v','error','-protocol_whitelist','file,pipe','-select_streams','v:0',
                '-show_entries','stream=codec_name,width,height:format=duration','-of','json',str(self.path)])
            timer=QTimer(self)
            timer.setSingleShot(True)
            timer.timeout.connect(self.probe.kill)
            timer.start(5000)

    def done(self,result):
        self.probe.kill()
        self.probe.waitForFinished(300)
        super().done(result)

    def describe(self,code,*args):
        import json
        if code:return
        try:
            data=json.loads(bytes(self.probe.readAllStandardOutput()))
            stream=data['streams'][0]
            text=f"{stream['width']} × {stream['height']}    /    {stream['codec_name'].upper()}"
            duration=data.get('format',{}).get('duration')
            if duration:text+=f'    /    {float(duration):.2f} s'
            self.media.setText(text)
        except (ValueError,TypeError,KeyError,IndexError):pass

    def copy(self):
        from PyQt6.QtWidgets import QApplication
        QApplication.clipboard().setText(str(self.path))
        self.accept()
