"""Console presentation for offline accounts. No volume or account operations."""
from PyQt6.QtCore import Qt, QTimer, QRectF, QEvent
from PyQt6.QtGui import QColor, QPainter, QPixmap, QPen
from PyQt6.QtWidgets import (QComboBox, QGridLayout, QHBoxLayout, QLabel,
                             QSizePolicy, QVBoxLayout, QWidget, QStackedWidget)
from instruments import reduced_motion, art, bg, cream, dark, drawicon, font, Key, MenuKey, leaf, line, mint, poly
from pressdialog import PressDialog
from fields import frame
from dumbass import contours


def caption(text, size=12, color=mint, display=False):
    item = QLabel(text)
    item.setTextFormat(Qt.TextFormat.PlainText)
    item.setFont(font(size, True, display))
    item.setStyleSheet('color:'+color)
    return item


class Imprint(QWidget):
    """Halftone ID portrait with a travelling highlight, printed once per size."""
    def __init__(self):
        super().__init__()
        self.setMinimumHeight(66)
        self.setMaximumHeight(148)
        self.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Expanding)
        self.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents)
        self.printed = None
        self.band = 0
        self.timer = QTimer(self)
        self.timer.timeout.connect(self.step)

    def showEvent(self, event):
        if not reduced_motion():self.timer.start(50)

    def hideEvent(self, event):
        self.timer.stop()

    def step(self):
        self.band = (self.band+2) % (self.height()+42)
        self.update()

    def compose(self):
        w,h = self.width(), self.height()
        self.printed = QPixmap(w,h)
        self.printed.fill(QColor(dark))
        p = QPainter(self.printed)
        p.drawPixmap(0,0,w,h,QPixmap(str(art/'press_ground.png')))
        p.fillRect(0,0,w,h,QColor(3,28,16,136))
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(QColor(leaf))
        p.drawPolygon(poly([(0,0),(w*.48,0),(w*.48-h*.65,h),(0,h)]))
        p.setPen(QColor(bg))
        p.setFont(font(11,True))
        p.drawText(16, 22, 'WINDOWS   /   NTFS' if w>340 else 'WINDOWS')
        drawicon(p,'win',15,30,min(h-47,50),bg)
        for j in range(12):
            p.fillRect(16+j*6,h-10,2+(j%3),5,QColor(bg))
        # Print a bust at an angle to the dot grid. Keep the shading deterministic.
        cx = int(w*.74)
        for y in range(0,h,3):
            for x in range(cx-h//2+(y//3)%2,cx+h//2,3):
                u, v = (x-cx)/h, y/h
                if (u/.19)**2+((v-.35)/.227)**2<1 or (u/.43)**2+((v-1.06)/.43)**2<1:
                    side = 3 if u+v*.45<.21 else 2 if u+v*.45<.48 else 1
                    p.fillRect(x,y,side,side,QColor(cream if side==3 else leaf))
        p.setPen(QPen(QColor(leaf),1))
        for x,dx in ((cx-h*.48,1),(cx+h*.48,-1)):
            for y,dy in ((9,1),(h-10,-1)):
                p.drawPolyline(poly([(x,y+dy*10),(x,y),(x+dx*10,y)]))
        p.end()

    def paintEvent(self, event):
        if self.printed is None or self.printed.size()!=self.size():
            self.compose()
        p = QPainter(self)
        p.drawPixmap(0,0,self.printed)
        h = self.height()
        x = int(self.width()*.74-h*.5)
        for j in range(6):
            p.fillRect(x,self.band-j*2,h,1,QColor(134,238,118,180-j*29))
        p.end()


class Guide(QWidget):
    """Idle state only. The first log message replaces the guide until a rescan."""
    entries = [
        ('READ ONLY', 'List accounts', 'Inspect local names and Administrators membership on the selected Windows volume.'),
        ('BACKUP REQUIRED', 'Change account', 'Only SAM, existing logs and rollback metadata are saved. Review space before applying.'),
        ('RESTORE', 'Roll back', 'Restore a verified backup. Rollback is refused if the database or its registry logs have changed since the saved operation.'),
        ('READ ONLY', 'Compare accessibility', 'Compare accessibility files against a trusted reference from the same Windows build and update level.'),
        ('SESSION ONLY', 'Session audit', 'Review inspection times, volume identifiers and outcomes. This record expires at shutdown.'),
    ]

    def __init__(self):
        super().__init__()
        frame(self)
        self.index = 0

    def eventFilter(self, obj, event):
        if event.type() in (QEvent.Type.Enter, QEvent.Type.FocusIn):
            self.index = int(obj.number)-1
            self.update()
        return False

    def paintEvent(self, event):
        p = QPainter(self)
        w,h = self.width(),self.height()
        p.fillRect(self.rect(),QColor(dark))
        p.setOpacity(.25)
        width = min(370,w*2//3)
        p.drawPixmap(w-width,0,contours(width,h,leaf,.92*self.index))
        p.setOpacity(1)
        inset = min(32,w//20)
        mode,title,help_text = self.entries[self.index]
        p.setPen(QColor(leaf))
        p.setFont(font(13,True))
        p.drawText(inset,inset+9,f'0{self.index+1}   /   {mode}')
        p.setPen(QColor(cream))
        p.setFont(font(min(38,max(20,(w-2*inset)//13)),True,True))
        baseline = max(inset+48,int(h*.38))
        p.drawText(inset,baseline,title)
        p.setFont(font(14 if h<280 else 16))
        p.drawText(QRectF(inset,baseline+14,w-2*inset,h-baseline-16),
                   Qt.TextFlag.TextWordWrap,help_text)
        if h>255:
            for i in range(len(self.entries)):
                p.fillRect(inset+i*32,h-inset,27,5,QColor(leaf if i==self.index else line))
        p.end()


def account_layout(console, box):
    """Keep the live output and the volume picker visible together."""
    left = QVBoxLayout()
    left.setSpacing(6 if console.compact else 10)
    right = QVBoxLayout()
    right.setSpacing(9)
    layout = QHBoxLayout()
    layout.setSpacing(14 if console.compact else 24)
    layout.addLayout(left, 39)
    layout.addLayout(right, 61)
    box.addLayout(layout,1)
    left.addWidget(Imprint(), 2)
    guide = Guide()
    actions = []
    for i, (name, action, icon) in enumerate((
        ('List accounts',console.listAccounts,'user'),
        ('Change account',console.changeAccount,'settings'),
        ('Roll back',console.rollbackAccount,'history'),
        ('Compare accessibility',console.compareAccessibility,'verify'),
        ('Session audit',console.accountAudit,'file')
    ),1):
        button = MenuKey(name,action,icon,f'{i:02}',actions)
        # Share the available height down to each key's minimum. Otherwise
        # the outer page scrolls over the last action even at 800 x 600.
        button.setSizePolicy(QSizePolicy.Policy.Expanding,QSizePolicy.Policy.Ignored)
        button.setMinimumWidth(255)
        button.installEventFilter(guide)
        left.addWidget(button,1)
    right.addWidget(caption('WINDOWS VOLUME',12,leaf))
    pick = QHBoxLayout()
    console.vol = QComboBox()
    console.vol.setAccessibleName('Windows volume')
    console.vol.setMinimumWidth(120)
    console.vol.setSizeAdjustPolicy(QComboBox.SizeAdjustPolicy.AdjustToMinimumContentsLengthWithIcon)
    console.vol.setProperty('accountsOnly', True)
    pick.addWidget(console.vol,1)
    rescan = Key('RESCAN',console.rescan,'reload',mini=True)
    rescan.setFixedWidth(116)
    pick.addWidget(rescan)
    right.addLayout(pick)
    info = caption('Fully shut down Windows. Account edits save only SAM, logs and rollback metadata.',13)
    info.setWordWrap(True)
    right.addWidget(info)
    right.addSpacing(3)
    header = QHBoxLayout()
    label = caption('OPERATION',12,leaf)
    header.addWidget(label)
    header.addWidget(console.bar,1)
    right.addLayout(header)
    stack = QStackedWidget()
    stack.addWidget(guide)
    stack.addWidget(console.display)
    right.addWidget(stack,1)
    def show_output():
        active = not console.readout.document().isEmpty()
        stack.setCurrentIndex(int(active))
        label.setText('SESSION OUTPUT' if active else 'OPERATION')
    console.readout.textChanged.connect(show_output)


class AccountMenu(PressDialog):
    def __init__(self, parent, names, volume, selected=None):
        super().__init__(parent)
        self.setWindowTitle('Change account')
        layout = QGridLayout(self)
        layout.setContentsMargins(25,24,31,22)
        layout.setSpacing(10)
        title=caption('CHANGE ACCOUNT',27,cream,True)
        layout.addWidget(title,0,0,1,2)
        if selected:
            rid,name,state,admin=selected
            title.setText(title.fontMetrics().elidedText(name,Qt.TextElideMode.ElideRight,530))
            title.setAccessibleName(name)
            volume=f'RID {rid}   /   {state.upper()}   /   {"ADMINISTRATORS" if admin else "LOCAL ACCOUNT"}\n{volume}'
        device = caption(volume,13,leaf)
        device.setWordWrap(True)
        layout.addWidget(device,1,0,1,2)
        for row, name in ((2,'ACCOUNT STATE'), (4,'ADMINISTRATORS')):
            layout.addWidget(caption(name),row,0,1,2)
        for i, (name, kind) in enumerate(zip(names, ('power','close','plus','minus'))):
            button = Key(name,lambda n=i:self.done(n+1),kind)
            button.setMinimumWidth(min(280,max(196,(parent.width()-84)//2)))
            button.setAutoDefault(False)
            if selected:
                # The two actions in each row are opposites.
                active=state.startswith('enabled') if i<2 else admin
                button.setEnabled(bool(i%2)==active)
            layout.addWidget(button,3+2*(i//2),i%2)
        cancel = Key('CANCEL',self.reject,'back',mini=True)
        layout.addWidget(cancel,6,0,1,2)
        cancel.setDefault(True)
        cancel.setFocus()
