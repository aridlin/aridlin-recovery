"""Boot diagnosis is deliberately separate from repair actions."""
import json
from PyQt6.QtWidgets import QHBoxLayout
from accountview import caption
from diagnosis import Finding
from healthview import Cards
from instruments import Key


def page(c):
    box=c.page('Windows boot')
    head=QHBoxLayout()
    head.addWidget(caption('READ ONLY    /    Boot files and UEFI order',12),1)
    head.addWidget(Key('RESCAN',c.bootScan,'reload',mini=True))
    box.addLayout(head)
    note=caption('Header checks cannot confirm authenticity, valid BCD entries or a successful boot.',12)
    note.setWordWrap(True)
    box.addWidget(note)
    c.bootScan()


def show(c,records):
    states={item['state'] for item in records}
    c.journal.add('boot-check','Review' if 'REVIEW' in states else 'Incomplete' if 'UNKNOWN' in states else 'Completed')
    cards=Cards()
    cards.populate(Finding(**record) for record in records)
    c.notify(json.dumps(records,indent=2,ensure_ascii=False))
    c.present(cards)
