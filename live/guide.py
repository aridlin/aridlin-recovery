"""Guided entry points. Opening a route never commits a repair."""
from PyQt6.QtWidgets import QComboBox,QHBoxLayout
from instruments import Key
from healthview import diagnosis_page
from rescueview import page as rescue
from bootview import page as boot
from topology import page as partitions


def routes(c):
    return [
        ('Full system diagnosis','SYSTEM DIAGNOSIS',lambda:diagnosis_page(c),
         'Review drive health, temperatures, battery and memory before changing anything.',
         'Save the report. Resolve hardware warnings before trying a repair.'),
        ("Windows won’t boot",'BOOT CHECK',lambda:boot(c),
         'Inspect the Windows loader, EFI boot manager, BCD header and firmware boot order read-only.',
         'Back up important data first. Use Startup Repair from Windows Recovery if the drive is healthy.'),
        ('Failing disk','DISK RESCUE',lambda:rescue(c),
         'Stop writes. Prepare an unmounted ext4 partition on another disk with room for the entire source.',
         'Check unreadable ranges and retain the map. A retry adds workload to a failing disk.'),
        ('Lost files','PARTITION MAP',lambda:partitions(c),
         'Stop writing to the affected disk. Identify the source partition and a separate recovery destination.',
         'Image the source first. The map shows existing partitions. Deleted-file scanning is a separate step.'),
        ('Windows crash','SYSTEM DIAGNOSIS',lambda:diagnosis_page(c),
         'Check storage and temperatures. Run the separate memory sample if RAM is suspect.',
         'Preserve crash dumps and event logs before repair. A passing sample cannot rule out a RAM fault.'),
        ('Network failure','NETWORK',c.network,
         'Inspect the active adapter, link state and IP address in the live system.',
         'Reconnect the cable or select Wi-Fi. Check that the adapter receives an address.'),
    ]


def page(c,selected=None):
    box=c.page('Guided recovery')
    options=routes(c)
    picker=QComboBox()
    picker.setAccessibleName('Recovery goal')
    picker.addItems([route[0] for route in options])
    picker.setSizeAdjustPolicy(picker.SizeAdjustPolicy.AdjustToMinimumContentsLengthWithIcon)
    if selected is None:
        scan=getattr(c,'lastScan',None)
        if scan and any(r.group=='Storage' and r.state=='REVIEW' for r in scan.items):
            selected=2
    picker.setCurrentIndex(selected or 0)
    def launch():
        index=picker.currentIndex()
        _,name,action,_,_=options[index]
        c.nested(action,lambda:page(c,index),name)
    go=Key('',launch,'play')
    go.setMinimumWidth(210)
    row=QHBoxLayout()
    row.addWidget(picker,1)
    row.addWidget(go)
    box.addLayout(row)
    def describe(index):
        _,name,_,before,after=options[index]
        go.setText(name)
        scan=getattr(c,'lastScan',None)
        title='BEFORE YOU START'
        if index==2 and scan and any(r.group=='Storage' and r.state=='REVIEW' for r in scan.items):
            title='STORAGE WARNING   /   LAST SCAN'
        c.instructions(title+'\n'+before+'\n\nNEXT CHECK\n'+after)
    picker.currentIndexChanged.connect(describe)
    describe(picker.currentIndex())
