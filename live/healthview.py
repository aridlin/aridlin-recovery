"""Keyboard-first Dither Press instrumentation for the health report."""
from PyQt6.QtCore import Qt, QSize, QRect, QTimer
from PyQt6.QtGui import QColor, QFontMetrics, QPen
from PyQt6.QtWidgets import (QApplication,QComboBox, QHBoxLayout, QListWidget, QListWidgetItem,
    QStyledItemDelegate, QStyle, QVBoxLayout, QWidget)
from accountview import caption
from dumbass import gradient, DOTS, RISING
from instruments import Key, font, bg, dark, line, mint, leaf, cream, drawicon, poly
from ntfs_ui import toggle
from diagnosis import Scan

AMBER = '#ffb667'
TONES = {'REVIEW':AMBER,'PASS':leaf,'INFO':mint,'UNKNOWN':'#afb9ac'}
ICONS = {'System':'chip','Storage':'disk','Thermal':'settings','Power':'power',
         'Network':'net','USB':'usb','Journal':'history','Boot':'win'}
WRAP = Qt.TextFlag.TextWordWrap


class Instrument(QStyledItemDelegate):
    def __init__(self,parent):
        super().__init__(parent)
        self.fill = {color:gradient(138,100,color,RISING if color==AMBER else DOTS)
                     for color in TONES.values()}
        self.title = font(15,True)
        self.detail = font(13)

    def heights(self, width, item):
        width = max(120,width-179)
        return [QFontMetrics(f).boundingRect(0,0,width,10000,WRAP,t).height()
                for f,t in [(self.title,item.title),(self.detail,item.detail)]]

    def sizeHint(self,option,index):
        entry=index.data(Qt.ItemDataRole.UserRole)
        h=sum(self.heights(self.parent().viewport().width(),entry))
        return QSize(0,max(72,h+30))

    def paint(self,p,option,index):
        item=index.data(Qt.ItemDataRole.UserRole)
        p.save()
        p.translate(option.rect.topLeft())
        w,h=option.rect.width(),option.rect.height()-4
        selected=bool(option.state & QStyle.StateFlag.State_Selected)
        tint=TONES[item.state]
        p.setBrush(QColor('#11452c' if selected else dark))
        p.setPen(QPen(QColor(leaf if selected else line)))
        p.drawPolygon(poly([(0,0),(w-14,0),(w-1,13),(w-1,h-1),(0,h-1)]))
        p.fillRect(0,9,3,h-18,QColor(tint))
        p.setOpacity(.26)
        p.drawPixmap(w-128,2,112,h-4,self.fill[tint])
        p.setOpacity(1)
        drawicon(p,ICONS.get(item.group,'file'),14,(h-25)/2,25,tint)
        title,detail=self.heights(w,item)
        top=(h-title-detail-5)//2
        p.setFont(self.title)
        p.setPen(QColor(cream))
        p.drawText(QRect(55,top,w-179,title),WRAP,item.title)
        p.setFont(self.detail)
        p.setPen(QColor(mint))
        p.drawText(QRect(55,top+title+5,w-179,detail),WRAP,item.detail)
        p.setPen(QColor(tint))
        p.setFont(font(13,True))
        p.drawText(w-109,h//2-4,item.state)
        p.setFont(font(11))
        p.drawText(w-109,h//2+15,item.group.upper())
        p.restore()


class Cards(QListWidget):
    def __init__(self):
        super().__init__()
        self.setItemDelegate(Instrument(self))
        self.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        self.setVerticalScrollMode(self.ScrollMode.ScrollPerPixel)
        self.setStyleSheet('QListWidget {background:'+bg+';border:0;padding:0}'
                           'QListWidget:focus {border:1px solid '+leaf+'}')
        self.setMinimumHeight(98)

    def resizeEvent(self,event):
        super().resizeEvent(event)
        self.scheduleDelayedItemsLayout()

    def populate(self,items):
        self.clear()
        for item in items:
            row=QListWidgetItem()
            row.setData(Qt.ItemDataRole.UserRole,item)
            row.setData(Qt.ItemDataRole.AccessibleTextRole,
                        ' '.join((item.group,item.state,item.title,item.detail)))
            self.addItem(row)


class Dashboard(QWidget):
    def __init__(self,scan,previous='All findings'):
        super().__init__()
        layout=QVBoxLayout(self)
        layout.setContentsMargins(0,0,0,0)
        head=QHBoxLayout()
        self.filter=QComboBox()
        self.filter.setAccessibleName('Filter findings')
        self.filter.addItem('All findings')
        if scan.warnings or scan.unknown:
            self.filter.addItem('Needs review')
        self.filter.addItems(sorted({r.group for r in scan.items}))
        self.filter.setCurrentText(previous)
        head.addWidget(self.filter)
        head.addStretch()
        head.addWidget(caption(f'{scan.warnings:02} FOR REVIEW',13,AMBER if scan.warnings else leaf))
        head.addWidget(caption(f'  /  {scan.unknown:02} UNKNOWN',13,mint))
        layout.addLayout(head)
        self.cards=Cards()
        layout.addWidget(self.cards)
        def select(group):
            self.cards.populate(r for r in scan.items if group=='All findings' or group==r.group
                or (group=='Needs review' and r.state in ('REVIEW','UNKNOWN')))
        self.filter.currentTextChanged.connect(select)
        select(self.filter.currentText())


def diagnosis_page(console):
    box=console.page('System diagnosis')
    row=QHBoxLayout()
    refresh=Key('SCAN',console.diagnose,'reload',mini=True)
    row.addWidget(refresh)
    export=Key('SAVE REPORT',console.exportHealth,'file',mini=True)
    row.addWidget(export)
    if getattr(console,'memoryTest',None):row.addWidget(Key('RAM TEST',console.memoryTest,'chip',mini=True))
    box.addLayout(row)
    status=QHBoxLayout()
    stamp=caption('READ ONLY',12)
    status.addWidget(stamp,1)
    repeat=toggle('Monitor every 60 s')
    status.addWidget(repeat)
    box.addLayout(status)
    timer=QTimer(console.control)
    timer.setInterval(60000)
    def tick():
        if (repeat.isVisible() and not console.busy and not QApplication.activeModalWidget()
                and not QApplication.activePopupWidget()):
            console.diagnose()
    timer.timeout.connect(tick)
    repeat.toggled.connect(lambda on:timer.start() if on else timer.stop())
    console.scanExport=export
    console.scanStamp=stamp
    console.scanFilter='All findings'
    console.diagnose()


def show_scan(console,data):
    scan=Scan(data)
    console.lastScan=scan
    console.journal.add('diagnose','Review' if scan.warnings else 'Incomplete' if scan.unknown else 'Completed')
    console.scanExport.setEnabled(True)
    console.scanStamp.setText('READ ONLY   /   '+scan.time[11:19])
    console.notify(scan.details())
    dashboard=Dashboard(scan,console.scanFilter)
    dashboard.filter.currentTextChanged.connect(lambda value:setattr(console,'scanFilter',value))
    console.present(dashboard)
