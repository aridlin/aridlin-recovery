from PyQt6.QtWidgets import QHBoxLayout
from instruments import Key
from accountview import caption
from diagnosis import Finding
from healthview import Cards
from journal import ACTIONS


def page(c):
    box=c.page('Recovery journal')
    row=QHBoxLayout()
    save=Key('SAVE REPORT',lambda:c.saveReport('Journal',c.journal.report(),stamp),'file',mini=True)
    row.addWidget(save)
    row.addWidget(Key('REFRESH',lambda:refresh(),'reload',mini=True))
    box.addLayout(row)
    stamp=caption('',12)
    stamp.setWordWrap(True)
    box.addWidget(stamp)

    def refresh():
        entries=c.journal.rows()
        save.setEnabled(bool(entries))
        stamp.setText('Some records may be missing.' if c.journal.unavailable else
                      'Current session only. Save a report before shutdown.')
        if not entries:
            c.instructions('NO EVENTS YET\nRun a scan or a recovery operation to see its outcome here.')
            return
        cards=Cards()
        cards.populate(Finding('Journal',ACTIONS[action],time+'   /   '+outcome,
                               'INFO' if outcome=='Completed' else 'REVIEW')
                       for time,action,outcome in reversed(entries))
        c.notify(c.journal.report())
        c.present(cards)
    refresh()
