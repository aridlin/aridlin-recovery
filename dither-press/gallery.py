"""A standalone Dither Press specimen. All displayed values are local examples."""
import os
import sys
from pathlib import Path
from types import SimpleNamespace

from PyQt6.QtCore import Qt, QPoint
from PyQt6.QtGui import QPainter, QFontDatabase, QColor, QIcon, QPixmap, QRegion
from PyQt6.QtWidgets import (QApplication, QWidget, QLabel, QVBoxLayout,
                             QHBoxLayout, QStackedWidget, QGridLayout)

from instruments import (Frame, Key, Meter, PressReveal, art, bg, cream, dark,
                         drawicon, font, leaf, line, mint, poly)
from fields import PressLine, PressCombo, PressOutput
from pressmenu import PressMenu
from pressdialog import PressDialog
from platters import Platter
from checkview import Result
from statusviews import Snapshot
from results import AccountTiles
import dumbass


PALETTE = [('bg',bg), ('dark',dark), ('line',line), ('mint',mint), ('leaf',leaf), ('cream',cream)]
MEDIA = [('Disk','disk'), ('USB','usb'), ('Windows','win'), ('Windows USB','winusb'), ('SD card','sd')]
PATTERNS = ['Checks', 'Bars', 'Broken bars', 'Rising', 'Falling', 'Dots']


def label(text, size=13, tint=mint, display=False):
    item = QLabel(text)
    item.setTextFormat(Qt.TextFormat.PlainText)
    item.setFont(font(size, True, display))
    item.setStyleSheet('color:'+tint)
    return item


def icon(kind):
    image = QPixmap(24,24)
    image.fill(Qt.GlobalColor.transparent)
    p = QPainter(image)
    drawicon(p,kind,2,2,20,leaf)
    p.end()
    return QIcon(image)


def column(parent):
    box = QVBoxLayout(parent)
    box.setContentsMargins(0,0,0,0)
    box.setSpacing(12)
    return box


class Specimen(QWidget):
    """Press artwork masked by the selected screen pattern."""
    def __init__(self):
        super().__init__()
        self.setMinimumHeight(92)
        self.setMaximumHeight(195)
        self.fold = QPixmap(str(art/'press_fold.png'))
        self.family = 2

    def paintEvent(self, event):
        p = QPainter(self)
        w,h = self.width(),self.height()
        p.fillRect(self.rect(),QColor(bg))
        p.drawPixmap(w*56//100,0,dumbass.gradient(w-w*56//100,h,leaf,self.family))
        p.setPen(Qt.PenStyle.NoPen)
        for i in range(3):
            x = w-h*1.35+i*h*.47
            p.save()
            p.setClipRegion(self.region(x,h))
            p.drawPixmap(int(x-h*.55),0,int(h*1.1),h,self.fold)
            p.restore()
        p.setPen(QColor(cream))
        p.setFont(font(min(int(w*.071),int(h*.52)), True, True))
        p.drawText(0,0,w,h,Qt.AlignmentFlag.AlignVCenter,'DITHER PRESS')
        p.end()

    @staticmethod
    def region(x,h):
        return QRegion(poly([(x,0),(x+h*.36,0),(x-h*.13,h),(x-h*.49,h)]).toPolygon())


class Swatch(QWidget):
    def __init__(self, index):
        super().__init__()
        self.index = index
        self.setFixedHeight(32)

    def paintEvent(self,event):
        p = QPainter(self)
        p.drawPixmap(0,0,dumbass.gradient(self.width(),self.height(),leaf,self.index))
        p.end()


class Controls(QWidget):
    def __init__(self):
        super().__init__()
        box = column(self)
        self.title = PressLine('Studio')
        self.title.setAccessibleName('Volume label')
        self.title.setMaxLength(40)
        self.combo = PressCombo()
        self.combo.setAccessibleName('Medium')
        self.combo.addItems([name for name,_ in MEDIA])
        # Platter takes a tiny pane interface. No filesystem discovery runs here.
        self.pane = SimpleNamespace(owner=self,tree=self.title)
        self.active = self.pane
        self.job = False
        self.strip = Platter(self.pane,'01')
        box.addWidget(self.strip)
        inputs = QGridLayout()
        inputs.setHorizontalSpacing(14)
        inputs.addWidget(label('LABEL'),0,0)
        inputs.addWidget(label('MEDIUM'),0,1)
        inputs.addWidget(self.title,1,0)
        inputs.addWidget(self.combo,1,1)
        inputs.setColumnStretch(0,3)
        inputs.setColumnStretch(1,2)
        box.addLayout(inputs)
        row = QHBoxLayout()
        self.trigger = Key('MENU',self.popup,'folder')
        row.addWidget(self.trigger)
        row.addWidget(Key('DIALOG',self.dialog,'user'))
        self.activity = Key('ACTIVITY',self.toggle,'play',primary=True)
        row.addWidget(self.activity)
        box.addLayout(row)
        self.meter = Meter()
        self.meter.set(.64)
        box.addWidget(self.meter)
        self.output = PressOutput()
        self.output.setReadOnly(True)
        self.output.setAccessibleName('Current sample')
        box.addWidget(self.output,1)
        self.combo.currentIndexChanged.connect(self.refresh)
        self.title.textChanged.connect(self.refresh)
        self.refresh()

    def refresh(self):
        title = self.title.text().strip() or 'Untitled'
        medium,kind = MEDIA[self.combo.currentIndex()]
        self.pane.cwd = SimpleNamespace(name=title)
        self.pane.volume = medium.upper()+'   /   128 GiB'
        self.strip.kind = kind
        self.strip.update()
        activity = 'BUSY' if self.job else '64%'
        self.output.setPlainText(f'LABEL       {title}\nMEDIUM      {medium}\nMETER       {activity}')

    def popup(self, pos=None):
        menu = PressMenu(self,'MEDIUM','disk')
        for index,(name,kind) in enumerate(MEDIA):
            menu.addAction(icon('win' if kind=='winusb' else kind),name,
                           lambda checked=False,i=index:self.combo.setCurrentIndex(i))
        menu.exec(pos or self.trigger.mapToGlobal(QPoint(0,self.trigger.height())))
        menu.deleteLater()

    def contextMenuEvent(self,event):
        self.popup(event.globalPos())

    def dialog(self):
        dialog = PressDialog(self)
        dialog.setWindowTitle('Volume label')
        dialog.setMinimumWidth(390)
        box = QVBoxLayout(dialog)
        box.setContentsMargins(24,25,24,24)
        box.setSpacing(14)
        box.addWidget(label('VOLUME LABEL',22,cream,True))
        field = PressLine(self.title.text())
        field.setMaxLength(self.title.maxLength())
        box.addWidget(field)
        row = QHBoxLayout()
        row.addWidget(Key('APPLY',dialog.accept,'verify',primary=True))
        row.addWidget(Key('CANCEL',dialog.reject,'close'))
        box.addLayout(row)
        field.selectAll()
        field.returnPressed.connect(dialog.accept)
        if dialog.exec():
            self.title.setText(field.text())
        dialog.deleteLater()

    def toggle(self):
        self.job = not self.job
        self.activity.setText('STOP' if self.job else 'ACTIVITY')
        self.activity.iconName = 'close' if self.job else 'play'
        self.meter.set(-1 if self.job else .64)
        self.refresh()


class Gallery(Frame):
    def __init__(self):
        super().__init__()
        self.setWindowTitle('Dither Press')
        self.setMinimumSize(840,600)
        self.resize(1200,760)
        shell = QVBoxLayout(self)
        shell.setContentsMargins(46,15,46,16)
        shell.setSpacing(0)
        head = QHBoxLayout()
        head.addSpacing(38)
        head.addWidget(label('ARIDLIN',20,cream,True))
        head.addStretch()
        head.addWidget(label('INTERFACE   /   COMPONENT GALLERY',13,leaf))
        shell.addLayout(head)
        shell.addSpacing(44)
        self.hero = Specimen()
        shell.addWidget(self.hero,2)
        shell.addSpacing(16)
        body = QHBoxLayout()
        body.setSpacing(28)
        menu = QVBoxLayout()
        menu.setSpacing(10)
        body.addLayout(menu, 34)
        self.deck = QStackedWidget()
        body.addWidget(self.deck,66)
        self.keys = []
        for i,(name,symbol,page) in enumerate([
            ('Controls','settings',Controls()), ('Dither','chip',self.dither()),
            ('Color & type','edit',self.palette_page()), ('Data views','file',self.results())
        ]):
            self.deck.addWidget(page)
            key = Key(name,lambda idx=i:self.select(idx),symbol,f'{i+1:02d}',i==0)
            menu.addWidget(key)
            self.keys.append(key)
        shell.addLayout(body,4)
        shell.addSpacing(45)
        foot = QHBoxLayout()
        for name,value in PALETTE:
            chip = QLabel()
            chip.setFixedSize(24,16)
            chip.setStyleSheet(f'background:{value}; border:1px solid {line}')
            foot.addWidget(chip)
            foot.addSpacing(8)
            foot.addWidget(label(value.upper(),12))
            foot.addStretch()
        shell.addLayout(foot)
        self.deck.widget(0).setFocusPolicy(Qt.FocusPolicy.StrongFocus)
        self.deck.widget(0).setFocus()

    def select(self,index):
        if index != self.deck.currentIndex():
            PressReveal(self.deck)
            self.deck.setCurrentIndex(index)
        for i,key in enumerate(self.keys):
            key.primary = i==index
            key.update()

    def dither(self):
        page = QWidget()
        box = column(page)
        box.setSpacing(6)
        box.addWidget(label('SCREEN PATTERN',13,leaf))
        for i,name in enumerate(PATTERNS):
            row = QHBoxLayout()
            key = Key(name,lambda n=i:self.screen_pattern(n),'reload',mini=True)
            key.setFixedWidth(150)
            row.addWidget(key)
            row.addWidget(Swatch(i),1)
            box.addLayout(row)
        box.addStretch()
        return page

    def screen_pattern(self,index):
        self.hero.family = index
        self.hero.update()

    def palette_page(self):
        page = QWidget()
        box = column(page)
        box.addWidget(label('Archivo Black',34,cream,True))
        box.addWidget(label('IBM Plex Mono     Aa  Żź  0123456789',16))
        grid = QGridLayout()
        for i,(name,value) in enumerate(PALETTE):
            swatch = label(f'   {name}   {value}',14)
            color = bg if i>=3 else cream
            swatch.setStyleSheet(f'background:{value}; color:{color}; border:1px solid {line}')
            swatch.setTextInteractionFlags(Qt.TextInteractionFlag.TextSelectableByMouse)
            swatch.setMinimumHeight(48)
            grid.addWidget(swatch,i//2,i%2)
        box.addLayout(grid,1)
        return page

    def results(self):
        page = QWidget()
        box = column(page)
        stack = QStackedWidget()
        snapshot = Snapshot()
        snapshot.display(('disk','Volumes','03'),[
            ('disk','STORAGE',[('01','Studio','128 GiB'),('02','Archive','64 GiB'),('03','Camera','16 GiB')])
        ])
        stack.addWidget(snapshot)
        stack.addWidget(AccountTiles([('01','Atlas','enabled',False),('02','Nova','disabled',False)]))
        stack.addWidget(Result('Proof ready',True,[('LABEL','Studio'),('MEDIUM','Disk')]))
        stack.addWidget(Result('Review required',False,[('LABEL','Untitled'),('FIELD','Volume label')]))
        choices = PressCombo()
        choices.setAccessibleName('Sample result style')
        choices.addItems(['Inventory','Tiles','Success','Warning'])
        choices.currentIndexChanged.connect(stack.setCurrentIndex)
        box.addWidget(choices)
        box.addWidget(stack,1)
        return page


if __name__ == '__main__':
    snapshot = '--preview' in sys.argv
    if snapshot:
        os.environ['QT_QPA_PLATFORM'] = 'offscreen'
    app = QApplication([])
    app.setStyle('Fusion')
    app.setStyleSheet('''
        QComboBox QAbstractItemView {background:#092c1a; color:#f4f1d9; border:1px solid #86ee76;
            selection-background-color:#86ee76; selection-color:#031c10;}
        QScrollBar {background:#031c10; width:10px; height:10px;}
        QScrollBar::handle {background:#216c41; min-height:20px; min-width:20px;}
        QScrollBar::add-line, QScrollBar::sub-line {width:0; height:0;}
    ''')
    for path in sorted(art.glob('*.ttf')):
        if QFontDatabase.addApplicationFont(str(path)) < 0:
            raise RuntimeError(f'Cannot load {path}')
    app.setFont(font(14))
    gallery = Gallery()
    gallery.show()
    if snapshot:
        app.processEvents()
        if not gallery.grab().save(str(Path(__file__).with_name('preview.png'))):
            raise OSError('Could not write preview.png')
    else:
        sys.exit(app.exec())
