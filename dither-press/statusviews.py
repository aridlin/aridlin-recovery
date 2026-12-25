"""Presentation of device inventory and network snapshots. No external calls."""
import html
import json
import re

from PyQt6.QtCore import Qt
from PyQt6.QtGui import QPainter, QColor, QPixmap
from PyQt6.QtWidgets import (QFrame, QHBoxLayout, QLabel, QScrollArea,
                             QSizePolicy, QVBoxLayout, QWidget)
from fields import frame
from dumbass import gradient, DOTS, RISING, FALLING, VERTICAL
from instruments import bg, cream, dark, drawicon, font, leaf, line, mint, poly


def device_fields(record):
    """NetworkManager escapes both colons and backslashes in terse mode."""
    fields = ['']
    escaped = False
    for ch in record:
        if escaped:
            fields[-1] += ch
            escaped = False
        elif ch == '\\':
            escaped = True
        elif ch == ':':
            fields.append('')
        else:
            fields[-1] += ch
    return fields


def interfaces(devices, addresses):
    # Keep IP-only interfaces, e.g. tunnels outside NetworkManager.
    entries = {}
    for record in devices.splitlines():
        fields = device_fields(record)
        if len(fields) == 4 and fields[0]:
            name, kind, state, profile = fields
            entries[name] = (kind, state, profile, [])
    for record in addresses.splitlines():
        fields = record.split()
        if len(fields) >= 2:
            name = fields[0].partition('@')[0]
            entry = entries.setdefault(name, ('', fields[1], '', []))
            entry[3].extend(addr for addr in fields[2:] if '/' in addr)
    return entries


def inventory(pci, disks, usb):
    drives, controllers, peripherals = [], [], []
    try:
        data = json.loads(disks)
    except ValueError:
        data = {}
    if isinstance(data, dict) and isinstance(data.get('blockdevices'), list):
        for d in data['blockdevices']:
            if not isinstance(d, dict) or not d.get('name'):
                continue
            bus = (d.get('tran') or '').upper()
            rotation = 'HDD' if d.get('rota') in (True, '1') else ''
            details = '   /   '.join(filter(None, (bus, rotation, d.get('size'))))
            drives.append((d['name'], d.get('model') or 'Block device', details))
    for record in pci.splitlines():
        match = re.match(r'^(\S+) (.+?): (.+)$', record)
        if match:
            addr, kind, name = match.groups()
            match = re.search('VGA|3D controller|Display|Ethernet|Network|Non-Volatile|SATA', kind)
            if match:
                label = {'Non-Volatile':'NVMe','3D controller':'3D'}.get(match[0],match[0])
                controllers.append((label, name, addr))
    for record in usb.splitlines():
        match = re.match(r'Bus (\d+) Device (\d+): ID (\S+)\s*(.*)', record)
        if match:
            bus, dev, ident, name = match.groups()
            peripherals.append((f'{bus} / {dev}', name or 'USB device', ident))
    return drives, controllers, peripherals


class Strip(QWidget):
    """Clipped press tab with the item count held at the opposite edge."""
    def __init__(self, symbol, title, detail, primary=False):
        super().__init__()
        self.symbol, self.title, self.detail = symbol, title, detail
        self.primary = primary
        self.setFixedHeight(56 if primary else 34)
        self.family = {'disk':RISING,'chip':VERTICAL,'usb':DOTS,'net':FALLING}.get(symbol,DOTS)

    def paintEvent(self, event):
        p = QPainter(self)
        w,h = self.width(),self.height()
        p.fillRect(self.rect(),QColor(dark))
        print_width = min(146,max(0,w-550))
        p.setOpacity(1 if self.primary else .45)
        if print_width:
            p.drawPixmap(w-print_width,0,gradient(print_width,h,leaf,self.family))
        p.setOpacity(1)
        p.setBrush(QColor(leaf if self.primary else line))
        p.setPen(Qt.PenStyle.NoPen)
        tab = min(w//2, 276 if self.primary else 210)
        p.drawPolygon(poly([(0,0),(tab,0),(tab-h*.65,h),(0,h)]))
        color = bg if self.primary else cream
        drawicon(p,self.symbol,12,h/4,h/2,color)
        p.setPen(QColor(color))
        p.setFont(font(22 if self.primary else 13,True,self.primary))
        left = 22+h//2
        p.drawText(left,0,tab-left-h//2,h,Qt.AlignmentFlag.AlignVCenter,self.title)
        p.setPen(QColor(cream if self.primary else leaf))
        p.setFont(font(15 if self.primary else 13,True))
        width = max(0,w-tab-print_width-14)
        p.drawText(tab,0,width,h,Qt.AlignmentFlag.AlignRight|Qt.AlignmentFlag.AlignVCenter,
                   p.fontMetrics().elidedText(self.detail,Qt.TextElideMode.ElideMiddle,width))
        p.end()


def field(text, tint, bold=False):
    result = QLabel(text)
    result.setTextFormat(Qt.TextFormat.PlainText)
    result.setToolTip('<qt>'+html.escape(text)+'</qt>')
    result.setFont(font(13,bold))
    result.setStyleSheet('color:'+tint)
    result.setTextInteractionFlags(Qt.TextInteractionFlag.TextSelectableByMouse)
    result.setSizePolicy(QSizePolicy.Policy.Ignored,QSizePolicy.Policy.Preferred)
    result.setWordWrap(True)
    return result


class Snapshot(QScrollArea):
    def __init__(self):
        super().__init__()
        self.setFrameShape(QFrame.Shape.NoFrame)
        self.setWidgetResizable(True)
        self.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        self.setStyleSheet('QScrollArea {background:'+bg+'}')

    def display(self, heading, sections):
        body = QWidget()
        body.setObjectName('inventory')
        body.setStyleSheet('#inventory {background:'+bg+'}')
        stack = QVBoxLayout(body)
        stack.setContentsMargins(0,0,4,0)
        stack.setSpacing(2)
        stack.addWidget(Strip(*heading,primary=True))
        for symbol,title,records in sections:
            stack.addSpacing(6)
            stack.addWidget(Strip(symbol,title,f'{len(records):02d}'))
            for tag, text, value in records or [('', 'No entries reported', '')]:
                row = QWidget()
                row.setObjectName('entry')
                row.setStyleSheet('#entry {background:#062416} #entry:hover {background:#11452c}')
                cells = QHBoxLayout(row)
                cells.setContentsMargins(14,7,14,7)
                cells.setSpacing(12)
                cells.addWidget(field(tag,leaf,True),3)
                label = field(text,cream)
                cells.addWidget(label,9)
                last = field(value,mint,True)
                last.setAlignment(Qt.AlignmentFlag.AlignRight|Qt.AlignmentFlag.AlignVCenter)
                cells.addWidget(last,4)
                stack.addWidget(row)
        stack.addStretch()
        self.setWidget(body)
        frame(self)
        self.verticalScrollBar().setValue(0)


class HardwareView(Snapshot):
    def load(self, kernel, pci, disks, usb):
        drives, controllers, peripherals = inventory(pci,disks,usb)
        self.display(('chip','Linux kernel',kernel or 'Unavailable'), [
            ('disk','STORAGE',drives),
            ('chip','PCI CONTROLLERS',controllers),
            ('usb','USB DEVICES',peripherals),
        ])


class NetworkView(Snapshot):
    def load(self, devices, addresses, active):
        entries = interfaces(devices,addresses)
        links, assigned = [], []
        for name,(kind,state,profile,ips) in entries.items():
            ident = '   /   '.join(filter(None,(kind.upper(),profile)))
            links.append((name,ident or '—',state.upper()))
            for addr in ips:
                assigned.append((name,addr,'IPv6' if ':' in addr else 'IPv4'))
        detail = active if isinstance(active,str) else ('ENABLED   /   relay' if active else 'DISABLED')
        self.display(('net','Linux SSH',detail), [
            ('net','INTERFACES',links),
            ('net','IP ADDRESSES',assigned),
        ])
