"""Linked mixed view and keyboard quick look for a single file pane."""
from pathlib import Path
from PyQt6.QtCore import QDateTime, QEvent, QPoint, QProcess, QRect, QSize, Qt, QTimer
from PyQt6.QtGui import QColor, QImage, QPainter, QPen, QPixmap
from PyQt6.QtWidgets import (QHBoxLayout, QLabel, QPlainTextEdit, QStyledItemDelegate,
                             QVBoxLayout, QWidget, QStyle)
from components import label
from directory import readable, PREVIEW_TYPES, IMAGE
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


def arrange(width,height,items):
    """Fit visible thumbnails in ordered bands, anchored to their detail rows.

    Each item contains its row centre and intrinsic bitmap size. Keep the spare
    space near its source. In dense stretches, route later connectors below
    the first picture so none of them run through a preview.
    """
    if not items or width<60 or height<12:
        return []
    room=width-45
    groups=[]
    i=0
    while i<len(items):
        group=[items[i]]
        i+=1
        limit=3 if room>=420 else 2 if room>=190 else 1
        while i<len(items) and len(group)<limit and items[i][0]-group[-1][0]<105:
            group.append(items[i])
            i+=1
        gap=10
        ratios=[max(.25,min(4,size.width()/size.height())) for _,size in group]
        space=room-gap*(len(group)-1)
        widths=[max(1,int(space*r/sum(ratios))) for r in ratios]
        ideal=max(min(245,size.height(),w*size.height()/size.width()) for w,(_,size) in zip(widths,group))
        groups.append((group,widths,max(32,round(ideal)+22)))
    # Reserve enough room for every group before placing the first one.
    total=sum(g[2] for g in groups)
    top=0
    result=[]
    heights=[min(ideal,height*ideal//total) for _,_,ideal in groups]
    left=height-sum(heights)
    for (group,widths,_),band in zip(groups,heights):
        centre=(group[0][0]+group[-1][0])//2
        y=max(top,min(centre-band//2,top+left))
        left-=y-top
        top=y+band
        pad=min(14,max(2,band//5))
        sizes=[]
        for w,(_,size) in zip(widths,group):
            bounds=QSize(min(size.width(),w),max(1,min(size.height(),band-2*pad)))
            sizes.append(size.scaled(bounds,Qt.AspectRatioMode.KeepAspectRatio).expandedTo(QSize(1,1)))
        slack=room-sum(s.width() for s in sizes)
        step=slack//(len(group)+1)
        x=34+step
        for n,size in enumerate(sizes):
            offset=(band-size.height())//2
            if len(group)>1:
                offset+=(n-1)*max(0,offset-pad)//2
            box=QRect(QPoint(x,y+offset),size)
            # Later columns need their own track below the previous column.
            track=y+band-2-(len(group)-1-n)*max(1,pad//2)
            result.append((box,n>0,track))
            x+=size.width()+step
    return result


class Details(QStyledItemDelegate):
    def __init__(self,pane):
        super().__init__(pane.tree)
        self.pane=pane

    def sizeHint(self,option,index):
        return QSize(95,32 if self.pane.compact else 53)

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
            if self.pane.model.mixed and box.width()>160:
                p.setPen(QColor(leaf if active else mint))
                p.setFont(font(11,True))
                number=f'{index.row()+1:02}'
                p.drawText(x,y+4,number)
                x+=max(28,p.fontMetrics().horizontalAdvance(number)+8)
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
        if self.pane.compact:
            if col==3:name=date.toString('dd MMM yy  HH:mm')
            if not col and change:name=change.upper()+'  '+name
            subtitle=''
        width=max(0,box.right()-x-4)
        p.setPen(QColor(leaf if active else cream))
        p.setFont(font(14 if not col else 12,not col))
        p.drawText(x,y-2 if subtitle else y+5,p.fontMetrics().elidedText(name,Qt.TextElideMode.ElideMiddle,width))
        if subtitle:
            p.setPen(QColor(mint))
            p.setFont(font(11))
            p.drawText(x,y+15,p.fontMetrics().elidedText(subtitle,Qt.TextElideMode.ElideRight,width))
        p.restore()


class Rail(QWidget):
    def __init__(self,pane):
        super().__init__()
        self.pane=pane
        self.drag_origin=None
        self.hover=None
        self.setAccessibleName('Linked thumbnails')
        self.setToolTip('Cycle previews, videos and images    Ctrl+Shift+I')
        self.original=Details(pane)
        pane.tree.setItemDelegate(self.original)
        self.cache=Thumbnails.shared()
        self.cache.ready.connect(self.receive)
        self.visible_keys=set()
        self.hit=[]
        self.delay=QTimer(self)
        self.delay.setSingleShot(True)
        self.delay.timeout.connect(self.update)
        self.hide()
        pane.tree.verticalScrollBar().valueChanged.connect(self.scrolled)
        pane.tree.selectionModel().selectionChanged.connect(self.update)
        pane.model.updated.connect(self.reflow)
        pane.model.modelReset.connect(self.reflow)
        self.setMouseTracking(True)

    def reflow(self):
        self.hit.clear()
        self.hover=None
        self.visible_keys.clear()
        if self.pane.model.mixed:
            self.update()

    def resizeEvent(self,event):
        self.reflow()

    def mode(self,show):
        self.pane.model.mixed=show
        self.pane.model.media=0
        self.setVisible(show)
        self.pane.columns()
        self.reflow()

    def scrolled(self):
        if self.isVisible():
            self.delay.start(55)
            self.reflow()

    def receive(self,key):
        if key in self.visible_keys and self.isVisible():
            self.update()

    def visible_previews(self):
        tree=self.pane.tree
        model=self.pane.model
        view=tree.viewport()
        first=tree.indexAt(QPoint(2,1))
        if not first.isValid():return
        types=(PREVIEW_TYPES,MOVIE,IMAGE)[model.media]
        for n in range(first.row(),len(model.rows)):
            index=model.index(n,0)
            rect=tree.visualRect(index)
            if rect.top()>=view.height():break
            row=model.rows[n]
            if not rect.intersects(view.rect()) or row.folder or row.suffix not in types:
                continue
            key=task(self.pane,n)
            self.visible_keys.add(key)
            value=self.cache.memory.get(key) if self.delay.isActive() else self.cache.request(key)
            if value and not value[0].isNull():
                yield n,min(view.height()-1,max(0,rect.center().y())),value[0]

    def paintEvent(self,event):
        tree=self.pane.tree
        model=self.pane.model
        view=tree.viewport()
        start=view.geometry().top()+tree.y()-self.y()
        w=self.width()
        p=QPainter(self)
        p.fillRect(self.rect(),QColor(bg))
        self.hit.clear()
        self.visible_keys.clear()
        entries=list(self.visible_previews())
        p.setFont(font(12,True))
        p.setPen(QColor(leaf))
        title=('MIXED','VIDEOS','IMAGES')[model.media]
        p.drawText(QRect(22,0,w-32,start),MIDDLE,f'{title}    /    {len(entries)}')
        p.fillRect(22,start-3,w-25,1,QColor(line))
        for x in range(max(w-65,145),w-8,6):
            p.drawLine(x,11,x-7,22)
        p.translate(0,start)
        p.setClipRect(0,0,w,view.height())
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        cells=arrange(w,view.height(),[(y,img.size()) for _,y,img in entries])
        for (n,y,image),(box,side,track) in zip(entries,cells):
            chosen=tree.selectionModel().isSelected(model.index(n,0))
            color=QColor(leaf if chosen else cream if n==self.hover else '#57976b')
            p.setPen(QPen(color,2 if chosen else 1))
            end=box.center().y() if not side else track
            points=[QPoint(0,y),QPoint(7,y),QPoint(28,end)]
            if side:
                x=box.center().x()
                points.extend([QPoint(x,end),QPoint(x,box.bottom())])
            else:
                points.append(QPoint(box.left(),end))
            p.drawPolyline(*points)
            p.fillRect(0,y-2,4,5,color)
            self.card(p,box,n,model.rows[n],image,color,chosen)
            self.hit.append((box.translated(0,start),n))
        p.end()

    def card(self,p,box,n,row,image,color,chosen):
        p.save()
        p.setRenderHint(QPainter.RenderHint.SmoothPixmapTransform)
        p.fillRect(box,QColor(dark))
        p.drawImage(box,image)
        if box.width()>29 and box.height()>32:
            p.setFont(font(11,True))
            ext=row.suffix[:7].upper()
            tag=f' {n+1:02} / {ext} ' if box.width()>110 else f'{n+1:02}'
            if p.fontMetrics().horizontalAdvance(tag)+5>box.width():
                tag=''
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

    def leaveEvent(self,event):
        self.hover=None
        self.update()

    def mouseMoveEvent(self,event):
        row=self.at(event)
        if self.hover!=row:
            self.hover=row
            self.update()
        if self.drag_origin is not None and event.buttons() & Qt.MouseButton.LeftButton:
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
        from PyQt6.QtWidgets import QApplication
        QApplication.sendEvent(self.pane.tree.viewport(),event)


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
