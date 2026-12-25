"""Read-only result views for the drive helper and image verifier."""
import re

from PyQt6.QtCore import Qt
from PyQt6.QtGui import QColor, QPainter, QPixmap
from PyQt6.QtWidgets import (QFrame, QHBoxLayout, QLabel, QScrollArea,
                             QVBoxLayout, QWidget)

from fields import frame
from dumbass import gradient, RISING, FALLING
from instruments import PrintedPanel, bg, cream, dark, drawicon, font, leaf, line, mint, poly


FILESYSTEMS = {
    'ntfsfix -n': 'NTFS', 'fsck.fat -n': 'FAT', 'fsck.exfat -n': 'exFAT',
    'e2fsck -fn': 'ext2 / ext3 / ext4', 'btrfs check --readonly': 'Btrfs',
    'xfs_repair -n': 'XFS',
}
SUCCESS = 'No errors reported by this check.'
STATUS = re.compile(r'^No errors reported by this check\.$|'
                    r'^Review results before any repair\. Exit code -?\d+\.$', re.M)
NOTICE = re.compile(r'\b(warn(?:ing)?s?|err(?:ors?)?|failed|failure|unable|corrupt\w*|'
                    r'dirty|invalid|inconsistent|damaged|unsafe|hibernat\w*|cannot|'
                    r'not clean|mismatch|bad sectors?|would (fix|modify|repair))\b', re.I)


def drive_summary(text):
    """Treat checker status and persistence of the report as independent results."""
    heading, _, body = text.strip().partition('\n')
    command, _, target = heading.removeprefix('Read only   /   ').rpartition(' ')
    fs = FILESYSTEMS.get(command)
    # Checker output can contain arbitrary volume data. Only the helper appends
    # the final summary. Missing or unfamiliar output must never indicate success.
    matches = list(STATUS.finditer(body))
    if not heading.startswith('Read only   /   ') or not fs or not target.startswith('/dev/') or not matches:
        return 'Review required', False, [('RESULT', text or 'No result received.')]
    status = matches[-1]
    result = status.group()
    output = body[:status.start()].strip()
    report = body[status.end():].strip()
    saved = re.fullmatch(r'Saved +/ +ARIDLOG +/ +([^/\n]+)',report)
    local = report=='Session only. No USB report requested.'
    notices = [s for s in output.splitlines()
               if NOTICE.search(re.sub(r'\b(?:no|0) errors?\b','',s,flags=re.I))]
    clean = result == SUCCESS and not notices
    rows = [('SOURCE', f'{target}   /   {fs}   /   Read only'), ('CHECK', result)]
    if not clean:
        rows.append(('REVIEW', '\n'.join(notices) or 'Review the full report before attempting repairs.'))
    if saved:
        rows.append(('ARIDLOG', saved[1]))
    else:
        rows.append(('USB REPORT', report or 'Report storage could not be confirmed.'))
    if fs == 'NTFS':
        rows.append(('NEXT', 'This probe is limited. Run read-only CHKDSK in Windows for a full check.'))
    if not clean:
        rows.append(('BACKUP', 'If the drive is failing, make an image before any further checks.'))
    title = 'Check complete' if clean else 'Review required'
    return title, clean and (bool(saved) or local), rows


def image_summary(text):
    summary = re.fullmatch(r'System image verified +/ +(\d+ MiB)\nSHA-256 +([0-9a-f]{64})', text.strip())
    if not summary:
        return 'Image not verified', False, [('RESULT', text or 'No result received.')]
    return 'Image verified', True, [('IMAGE', 'arid.sfs   /   '+summary[1]), ('SHA-256', summary[2])]


def caption(text, size, color, display=False):
    item = QLabel(text)
    item.setTextFormat(Qt.TextFormat.PlainText)
    item.setFont(font(size, True, display))
    item.setStyleSheet('color:'+color)
    return item


class Banner(QWidget):
    def __init__(self, title, passed):
        super().__init__()
        self.setFixedHeight(56)
        self.passed = passed
        layout = QHBoxLayout(self)
        layout.setContentsMargins(69,0,10,0)
        layout.addWidget(caption(title,24,bg,True))

    def paintEvent(self, event):
        p = QPainter(self)
        w,h = self.width(),self.height()
        paper = leaf if self.passed else cream
        p.fillRect(self.rect(),QColor(paper))
        p.setPen(Qt.PenStyle.NoPen)
        if w>460:
            width = min(224,w-340)
            p.drawPixmap(w-width,0,gradient(width,h,dark,RISING if self.passed else FALLING))
            p.setBrush(QColor(paper))
            p.drawPolygon(poly([(w-width-1,0),(w-width+52,0),(w-width,h),(w-width-1,h)]))
        p.setBrush(QColor(dark))
        p.drawPolygon(poly([(0,0),(68,0),(48,h),(0,h)]))
        if self.passed:
            drawicon(p,'verify',12,12,32,paper)
        else:
            p.fillRect(25,11,6,22,QColor(paper))
            p.fillRect(25,38,6,6,QColor(paper))
        p.end()


class Result(QWidget):
    def __init__(self, title, passed, rows):
        super().__init__()
        layout = QVBoxLayout(self)
        layout.setContentsMargins(0,0,0,0)
        layout.setSpacing(0)
        layout.addWidget(Banner(title,passed))
        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setFrameShape(QFrame.Shape.NoFrame)
        scroll.setStyleSheet(f"""
            QScrollArea {{background:{dark};}}
            QScrollBar {{background:{bg}; width:10px; height:10px;}}
            QScrollBar::handle {{background:{line}; min-width:20px; min-height:20px;}}
            QScrollBar::add-line, QScrollBar::sub-line {{width:0; height:0;}}
        """)
        body = PrintedPanel()
        body.setObjectName('resultRows')
        body.setStyleSheet('QWidget#resultRows {background:'+dark+'}')
        stack = QVBoxLayout(body)
        stack.setContentsMargins(16,6,16,6)
        stack.setSpacing(0)
        for key,value in rows:
            row = QHBoxLayout()
            row.setContentsMargins(0,8,0,8)
            name = caption(key,12,mint)
            name.setFixedWidth(100)
            row.addWidget(name,0,Qt.AlignmentFlag.AlignTop)
            detail = caption(value,14,cream)
            detail.setTextInteractionFlags(Qt.TextInteractionFlag.TextSelectableByMouse |
                                           Qt.TextInteractionFlag.TextSelectableByKeyboard)
            detail.setWordWrap(True)
            if key == 'SHA-256':
                # Keep the digest copyable as one string, even on small displays.
                detail.setWordWrap(False)
                detail.setMinimumWidth(detail.fontMetrics().horizontalAdvance(value)+2)
            row.addWidget(detail,1)
            stack.addLayout(row)
            rule = QWidget()
            rule.setFixedHeight(1)
            rule.setStyleSheet('background:'+line)
            stack.addWidget(rule)
        stack.addStretch()
        scroll.setWidget(body)
        layout.addWidget(scroll,1)
        frame(self)


class CheckView(Result):
    def __init__(self, text):
        super().__init__(*drive_summary(text))


class VerifyView(Result):
    def __init__(self, text):
        super().__init__(*image_summary(text))
