"""Dither Press console screens shared by the live desktop and UI preview."""
from PyQt6.QtWidgets import (QApplication,QWidget,QLabel,QHBoxLayout,QBoxLayout,QScrollArea,
    QFrame,QVBoxLayout,QStackedWidget,QPlainTextEdit,QComboBox)
from PyQt6.QtGui import QFontDatabase,QShortcut,QKeySequence,QPixmap
from instruments import *
from globe import Globe
from accountview import account_layout
from results import report
from pressdialog import PressDialog
import fields


def row(gap=10):
    layout=QHBoxLayout();layout.setContentsMargins(0,0,0,0);layout.setSpacing(gap)
    return layout
def label(text,size=14,color=cream,bold=False,display=False):
    a=QLabel(text);a.setFont(font(size,bold,display))
    a.setTextFormat(Qt.TextFormat.PlainText);a.setStyleSheet('color:'+color)
    return a
def rail(layout,*keys):
    a=row()
    for entry in keys:a.addWidget(Key(*entry))
    layout.addLayout(a)
def note(layout,text):
    text=label(text,14,mint); text.setWordWrap(True);layout.addWidget(text)
    return text

class Workspace(Frame):
    desktop=False

    def __init__(self):
        super().__init__()
        self.setWindowTitle('Aridlin Recovery')
        # A visible SSH switch must not force a tiled console to grow.
        self.setMinimumSize(398,300)
        self.busy=False;self.jobs=[];self.lastpage=0
        area=QApplication.primaryScreen().availableGeometry()
        self.compact=area.height()<700 or area.width()<990
        self.pad=max(32,min(110,area.width()//18))
        shell=QVBoxLayout(self); shell.setContentsMargins(self.pad,13,self.pad,13);shell.setSpacing(0)
        head=row(13);self.head=head
        self.brandName=label('ARIDLIN',20,cream,True,True)
        head.addWidget(self.brandName);head.addStretch()
        self.relay=None
        if not self.desktop:
            self.relay=self.createRelay()
            head.addWidget(self.relay)
            self.relay.changed.connect(self.syncRelay)
            self.relayAction=None
        self.hud=label('',13,leaf,True);head.addWidget(self.hud)
        head.addSpacing(15);self.clock=label('',14,cream,True);head.addWidget(self.clock)
        if self.desktop:
            self.headButtons=[]
        else:
            terminal=Key('SHELL',self.terminal,'terminal',mini=True)
            terminal.setFixedWidth(104)
            terminal.setFocusPolicy(Qt.FocusPolicy.TabFocus)
            head.addWidget(terminal)
            QShortcut(QKeySequence('Ctrl+Alt+T'),self,activated=self.terminal)
            power=Key('POWER',self.power,'power',mini=True);power.setFocusPolicy(Qt.FocusPolicy.TabFocus);power.setFixedWidth(104);head.addWidget(power)
            self.headButtons = [terminal,power]
        if hasattr(self,'displaySettings'):
            self.displayButton=Key('DISPLAYS',self.displaySettings,'settings',mini=True)
            head.insertWidget(head.count()-2,self.displayButton)
            self.headButtons.insert(0,self.displayButton)
            QShortcut(QKeySequence('D'),self,activated=self.displaySettings)
        for button in self.headButtons:
            button.setAccessibleName(button.text())
            button.setToolTip(button.text().title())
        shell.addLayout(head);shell.addSpacing(24)
        self.deck=QStackedWidget();shell.addWidget(self.deck,1)
        self.home=QWidget();self.deck.addWidget(self.home)
        layout=QHBoxLayout(self.home);layout.setContentsMargins(0,0,0,0);layout.setSpacing(18)
        nav=QVBoxLayout();nav.setSpacing(8);layout.addLayout(nav,46)
        nav.addStretch(1)
        self.title=label('RECOVERY',64,cream,True,True);nav.addWidget(self.title)
        self.title.setMinimumWidth(0);self.title.setSizePolicy(QSizePolicy.Policy.Ignored,QSizePolicy.Policy.Fixed)
        brand=QLabel();brand.setFixedHeight(8);brand.setPixmap(QPixmap(str(art/'press_rule.png')).scaled(196,8))
        nav.addWidget(brand);nav.addSpacing(8 if self.compact else 18)
        self.actions=self.homeActions()
        self.navKeys=[]
        self.origin=None
        self.parentPage=None
        for i,(name,fn,icon) in enumerate(self.actions,1):
            b=MenuKey(name,lambda n=i:self.openMenu(n),icon,f'{i:02}',self.navKeys)
            nav.addWidget(b,3)
            QShortcut(QKeySequence(str(i)),self.home,activated=lambda n=i:self.openMenu(n))
        from journalview import page as journal_page

        def launch(button,page):
            if self.busy or self.deck.currentIndex():return
            self.origin=button
            self.parentPage=None
            page(self)
            self.focusPage()
        if not self.desktop:
            from guide import page as guided_page
            guide=Key('GUIDE',lambda:launch(guide,guided_page),'play',mini=True)
        journal=Key('JOURNAL',lambda:launch(journal,journal_page),'history',mini=True)
        motion=Key('',self.toggleMotion,'settings',mini=True)
        self.motionKey=motion
        self.motionLabel()
        more=row(6)
        shortcuts=[('J',journal),('M',motion)]
        if not self.desktop:shortcuts.insert(0,('G',guide))
        for key,button in shortcuts:
            more.addWidget(button)
            QShortcut(QKeySequence(key),self.home,activated=button.click)
        nav.addLayout(more)
        nav.addSpacing(5)

        extras=self.extras()
        if extras:
            rail(nav,*extras)
        nav.addStretch(1)
        right=QVBoxLayout();layout.addLayout(right,54)
        self.globe=Globe();right.addWidget(self.globe,1)
        self.splitHome=layout
        shell.addSpacing(37)
        foot=row(14);foot.addWidget(label('RAM',12,mint,True))
        self.ram=Meter();self.ram.setFixedWidth(128);foot.addWidget(self.ram)
        self.amount=label('',12,mint);foot.addWidget(self.amount);foot.addStretch()
        self.mode=label('',12,mint);foot.addWidget(self.mode)
        self.uptime=label('',12,leaf,True);foot.addWidget(self.uptime)
        shell.addLayout(foot);shell.addSpacing(5)
        self.detail=QWidget()
        self.pages=QScrollArea()
        self.pages.setFrameShape(QFrame.Shape.NoFrame)
        self.pages.setWidgetResizable(True)
        self.pages.setStyleSheet('QScrollArea {border:0; padding:0; background:transparent}')
        self.pages.setWidget(self.detail)
        self.detail.setAutoFillBackground(False)
        self.deck.addWidget(self.pages)
        self.container=QVBoxLayout(self.detail);self.container.setContentsMargins(0,14,0,4)
        self.container.setSpacing(10)
        self.timer=QTimer(self);self.timer.timeout.connect(self.updateStats);self.timer.start(2000)
        self.updateStats()
        QShortcut(QKeySequence('Escape'),self,activated=self.back)
        QShortcut(QKeySequence('Alt+Left'),self,activated=self.back)
    def homeActions(self):
        return [('Drive check',self.disks,'disk'),('Files & imaging',self.files,'folder'),
                ('Hardware',self.hardware,'chip'),('Network & SSH',self.network,'net'),
                ('Windows tools',self.windows,'win')]

    def resizeEvent(self,e):
        super().resizeEvent(e)
        if not hasattr(self,'splitHome'):return
        w,h=self.width(),self.height()
        self.compact=w<990 or h<700
        self.pad=max(22,min(110,w//18))
        self.layout().setContentsMargins(self.pad,13,self.pad,13)
        self.head.setContentsMargins(max(0,85-self.pad),0,0,0)
        self.fitHeader()
        if hasattr(self,'pageTitle'):self.fitPageTitle()
        self.mode.setVisible(w>=680)
        self.ram.setFixedWidth(64 if w<520 else 128)
        narrow=w<740
        self.splitHome.setDirection(QBoxLayout.Direction.BottomToTop if narrow else QBoxLayout.Direction.LeftToRight)
        self.splitHome.setStretch(0,64 if narrow else 46)
        self.splitHome.setStretch(1,36 if narrow else 54)
        self.globe.setVisible(not narrow or h>=660)
        factor=.14 if narrow else .075
        self.title.setFont(font(min(104,max(30,int((w-self.pad*2-18)*factor)),int(h*.097)),True,True))
    def motionLabel(self):
        self.motionKey.setText('STILL' if reduced_motion() else 'MOTION')
        self.motionKey.setToolTip('Toggle reduced motion  /  M')

    def toggleMotion(self):
        set_reduced_motion(not reduced_motion())
        self.motionLabel()
        self.globe.updateMotion()

    def fitHeader(self):
        w=self.width()-(206 if self.relay and self.relay.state!='off' else 0)
        self.brandName.setVisible(w>=470)
        self.clock.setVisible(w>=570)
        self.hud.setVisible(w>=380)
        for button in self.headButtons:
            button.setFixedWidth(44 if w<630 or (len(self.headButtons)>2 and w<800) else 104)
            button.setText('' if button.width()==44 else button.accessibleName())
    def fitPageTitle(self):
        available=max(492,self.width()-self.pad*2-12)-266
        size=min(32 if self.compact else 44,int(available/(.68*len(self.pageTitle.text()))))
        self.pageTitle.setFont(font(max(18,size),True,True))
    def hot(self,f):
        if self.deck.currentIndex()==0:f()
    def slide(self,n):
        if n==0:PressReveal(self.deck)
        self.deck.setCurrentIndex(n)
    def back(self):
        if self.busy or not self.deck.currentIndex():return
        if self.parentPage:
            page,button=self.parentPage
            self.parentPage=None
            page()
            self.focusPage(button)
            return
        self.slide(0)
        if self.origin:self.origin.setFocus()
        else:self.setFocus()

    def nested(self,page,parent,button):
        self.parentPage=(parent,button)
        page()
        self.focusPage()

    def openMenu(self,n):
        if self.deck.currentIndex() or self.busy:return
        self.origin=self.navKeys[n-1]
        self.parentPage=None
        self.actions[n-1][1]()
        self.focusPage()

    def focusNextPrevChild(self,forward):
        if self.hasFocus() and self.deck.currentIndex()==0:
            self.navKeys[0 if forward else -1].setFocus(Qt.FocusReason.TabFocusReason)
            return True
        return super().focusNextPrevChild(forward)

    def keyPressEvent(self,event):
        if not self.deck.currentIndex() and not event.modifiers():
            if event.key() in (Qt.Key.Key_Down,Qt.Key.Key_Home,Qt.Key.Key_Up,Qt.Key.Key_End):
                self.navKeys[-1 if event.key() in (Qt.Key.Key_Up,Qt.Key.Key_End) else 0].setFocus()
                return
        super().keyPressEvent(event)

    def page(self,heading, *, split=False):
        PressReveal(self.deck)
        self.relayAction=None
        while self.container.count():
            it=self.container.takeAt(0)
            if it.widget():
                it.widget().hide()
                it.widget().deleteLater()
        body=QWidget();body.setMinimumWidth(552 if split else 492);self.container.addWidget(body)
        box=QVBoxLayout(body);box.setContentsMargins(0,0,0,0);box.setSpacing(9 if self.compact else 15)
        top=row()
        self.pageTitle=label(heading.upper(),18,cream,True,True)
        self.fitPageTitle()
        top.addWidget(self.pageTitle)
        top.addStretch()
        self.pages.horizontalScrollBar().setValue(0)
        self.pages.verticalScrollBar().setValue(0)
        self.details=Key('DETAILS',self.toggleDetails,'file',mini=True)
        self.details.setFixedWidth(122)
        self.details.hide()
        top.addWidget(self.details)
        back=Key('BACK',self.back,'back',mini=True);back.setFixedWidth(105);top.addWidget(back)
        self.backKey=back
        box.addLayout(top)
        controls=QWidget();self.control=controls
        group=QVBoxLayout(controls);group.setContentsMargins(0,0,0,0);group.setSpacing(9 if self.compact else 15)
        box.addWidget(controls, int(split))
        self.bar=Meter()
        self.readout=QPlainTextEdit();self.readout.setReadOnly(True);self.readout.setTabChangesFocus(True);self.readout.setMaximumBlockCount(0 if split else 400)
        self.display=QStackedWidget()
        self.display.addWidget(self.readout)
        if not split:
            box.addWidget(self.bar)
            box.addWidget(self.display,1)
        self.slide(1)
        back.setFocus()
        return group

    def focusPage(self,preferred=None):
        # Set the focus target before the first frame, so fast key sequences
        # never hit Back or a control from the previous page.
        controls=[w for w in self.control.findChildren(QWidget)
                  if isinstance(w,(Key,QComboBox)) and w.isEnabled()]
        if not controls:return
        selected=next((w for w in controls if isinstance(w,Key) and w.text()==preferred),None)
        if not selected:selected=next((w for w in controls if isinstance(w,QComboBox)),controls[0])
        selected.setFocus(Qt.FocusReason.TabFocusReason)
    def busyState(self,on):
        if on:
            focus=self.focusWidget()
            self.restoreFocus=focus if isinstance(focus,(Key,QComboBox)) and self.control.isAncestorOf(focus) else None
            self.backKey.setFocus()
        self.busy=on;self.control.setEnabled(not on);self.bar.set(-1 if on else 0)
        if not on and self.backKey.hasFocus():
            if self.restoreFocus:self.restoreFocus.setFocus()
            else:self.focusPage()
    def notify(self,t):
        self.details.hide()
        if self.display.count()>1:
            view=self.display.widget(1)
            self.display.removeWidget(view)
            view.deleteLater()
        self.readout.setPlainText(t)
    def present(self,view):
        if view is None:return
        if self.display.count()>1:
            previous=self.display.widget(1)
            self.display.removeWidget(previous)
            previous.deleteLater()
        self.display.addWidget(view)
        self.display.setCurrentWidget(view)
        self.details.setText('DETAILS')
        self.details.show()
    def toggleDetails(self):
        raw=self.display.currentIndex()==1
        self.display.setCurrentIndex(0 if raw else 1)
        self.details.setText('OVERVIEW' if raw else 'DETAILS')

    def disks(self):
        box=self.page('Drive check')
        from ntfs_ui import toggle
        options=row()
        options.addWidget(label('ARIDLOG',13,leaf,True))
        self.latest=toggle('Update NEXT.txt')
        self.archive=toggle('Save dated report')
        options.addWidget(self.latest)
        options.addWidget(self.archive)
        options.addStretch()
        options.addWidget(Key('NTFS TOOLS',lambda:self.nested(self.ntfs,self.disks,'NTFS TOOLS'),'win',mini=True))
        box.addLayout(options)
        choose=row();self.vol=QComboBox();self.vol.setMinimumWidth(120);self.vol.setSizeAdjustPolicy(QComboBox.SizeAdjustPolicy.AdjustToMinimumContentsLengthWithIcon)
        choose.addWidget(self.vol,1);refresh=Key('RESCAN',self.rescan,'reload',mini=True);refresh.setFixedWidth(116);choose.addWidget(refresh);box.addLayout(choose)
        rail(box,('CHECK VOLUME',self.inspect,'verify','',True),('OPEN READ ONLY',self.browse,'folder'),('DISKS',self.diskImages,'disk'))
        self.vol.currentIndexChanged.connect(self.explain);self.rescan()
    def explain(self):
        d=self.vol.currentData()
        if not d:return self.notify('No supported volumes found. Use Disks to inspect partition tables or unlock encrypted volumes, then rescan.')
        if any(d['mountpoints']):return self.notify('Unmount this volume in Disks before checking it, then rescan.')
        self.present(report([
            ('READ ONLY   /   '+d['fstype'].upper(), 'The NTFS probe checks basic consistency. Run CHKDSK in Windows for a complete check.' if d['fstype']=='ntfs' else 'Ready for a read-only filesystem check.',leaf),
            ('BEFORE CHECKING','If the disk is failing, make an image first.',cream),
            ('ARIDLOG','Select the reports to save to USB. Leave both unchecked for a session-only check.',mint)
        ]))
        self.details.hide()
    def ntfs(self):
        from bootfiles import TARGETS
        box=self.page('NTFS tools')
        pick=row()
        self.vol=QComboBox()
        self.vol.setProperty('ntfsOnly',True)
        self.vol.setSizeAdjustPolicy(QComboBox.SizeAdjustPolicy.AdjustToMinimumContentsLengthWithIcon)
        self.vol.setAccessibleName('NTFS volume')
        pick.addWidget(self.vol,1)
        pick.addWidget(Key('RESCAN',self.rescan,'reload',mini=True))
        pick.addWidget(Key('WINDOWS BAT',self.prepareWindows,'usb'))
        box.addLayout(pick)
        pick=row()
        self.bootFile=QComboBox()
        self.bootFile.addItems(TARGETS)
        self.bootFile.setAccessibleName('Windows boot file')
        pick.addWidget(self.bootFile,1)
        pick.addWidget(Key('INSPECT FILE',self.reviewBoot,'verify'))
        box.addLayout(pick)
        self.vol.currentIndexChanged.connect(self.ntfsHint)
        self.bootFile.currentIndexChanged.connect(self.ntfsHint)
        self.rescan()
    def ntfsHint(self):
        if not self.vol.currentData():
            return self.notify('Select an unlocked, unmounted NTFS volume. Use Disks to unmount it, then rescan.')
        self.instructions('WINDOWS BAT   /   ARIDLOG\nIf Windows starts, configure a script for this volume. Run it from the USB in Windows to check the disk and request a full shutdown.\n\nOFFLINE REPAIR   /   ORIGINAL VOLUME\nInspect the selected boot file before choosing its replacement. The original is saved alongside it with a .bak suffix. Image the drive first if it may be failing.\n\nSAVED SESSION\nRecovering an unclean volume can discard pending changes. Discarding hibernation loses the saved Windows session.')
    def instructions(self,text):
        self.notify(text)
        blocks=[]
        for section in text.split('\n\n'):
            title,_,detail=section.partition('\n')
            blocks.append((title,detail,leaf if detail else mint))
        self.present(report(blocks))
        self.details.hide()
    def files(self):
        box=self.page('Files & imaging')
        note(box,'To copy from a source without writing to it, choose Drive check and Open read only first.')
        rail(box,('FILES',self.openFiles,'folder','',True),('DISK IMAGES',self.diskImages,'disk'),('GPARTED',self.partitionEditor,'chip'))
        from rescueview import page as rescue_page
        from topology import page as topology_page
        rail(box,('DISK RESCUE',lambda:self.nested(lambda:rescue_page(self),self.files,'DISK RESCUE'),'disk'),
             ('PARTITION MAP',lambda:self.nested(lambda:topology_page(self),self.files,'PARTITION MAP'),'settings'))
        self.instructions('FILES\nCopy recovered files to a different physical disk. The live home folder is cleared on shutdown.\n\nDISK IMAGES\nSelect the source in Disks and choose Create Disk Image from the drive menu. Use a different drive for the image.\n\nGPARTED\nReview the target and pending operations before applying partition changes.')
    def hardware(self):
        box=self.page('Hardware')
        from healthview import diagnosis_page
        box.addWidget(Key('SYSTEM DIAGNOSIS',lambda:self.nested(
            lambda:diagnosis_page(self),self.hardware,'SYSTEM DIAGNOSIS'),'chip',primary=True))
        rail(box,('DRIVE HEALTH',self.driveHealth,'disk'),('VERIFY LIVE IMAGE',self.verify,'verify'),('REFRESH',self.inventory,'reload'))
        self.inventory()
    def offlineApps(self):
        from appview import picker
        picker(self)
    def windows(self):
        box=self.page('Windows tools')
        if self.hasRecovery():
            box.addWidget(Key('RESTART INTO WINDOWS RECOVERY',self.restartRecovery,'win'))
        note(box,'In Windows, open Recovery.exe on ARIDTOOLS with administrator approval.')
        rail(box,('OPEN TOOLS',lambda:self.partition('3','ARIDTOOLS'),'win'),('OPEN REPORTS',lambda:self.partition('4','ARIDLOG'),'folder'),('NTFS TOOLS',lambda:self.nested(self.ntfs,self.windows,'NTFS TOOLS'),'disk'),('OFFLINE ACCOUNTS',lambda:self.nested(self.accounts,self.windows,'OFFLINE ACCOUNTS'),'win'))
        from bootview import page as boot_page
        rail(box,('OFFLINE APPS',lambda:self.nested(self.offlineApps,self.windows,'OFFLINE APPS'),'copy'),
             ('BOOT CHECK',lambda:self.nested(lambda:boot_page(self),self.windows,'BOOT CHECK'),'verify'))
        self.instructions(
            'INPUT & DISPLAY   /   HID.BAT\n'
            'In Windows Recovery, choose Troubleshoot, then Command Prompt under Advanced options. '
            'Run G:\\HID.bat using the drive letter of ARIDTOOLS.\n\n'
            'RECOVERY.EXE   /   ARIDTOOLS\n'
            'Check a drive, review local accounts or restart into Advanced Startup. '
            'A password reset can make encrypted files inaccessible.\n\n'
            'INSTALL.EXE   /   ARIDTOOLS\n'
            'Choose offline installers and portable apps. For firmware settings, run Restart-to-UEFI.bat as administrator.\n\n'
            'NEXT.TXT   /   ARIDLOG\n'
            'Read the latest follow-up after a drive check. Dated reports keep earlier results.')
    def accounts(self):
        box=self.page('Offline Windows accounts', split=True)
        account_layout(self,box)
        self.vol.currentIndexChanged.connect(self.accountHint)
        self.rescan()
    def accountHint(self):
        self.notify('' if self.vol.currentData() else
                    'No available Windows volume. Unlock BitLocker or unmount the NTFS volume in Disks, then rescan.')
    def accountVolume(self):
        item=self.vol.currentData()
        if not item or item['fstype']!='ntfs' or any(item['mountpoints']):
            self.notify('Select an unlocked, unmounted Windows NTFS volume.');return None
        return item
    def network(self):
        box=self.page('Network & SSH')
        self.networkData=None
        note(box,'SSH access is limited to the live Linux relay account. Rebooting removes the key. Windows stays unchanged.')
        actions=row()
        actions.addWidget(Key('WI-FI',self.wifi,'net'))
        actions.addWidget(Key('CONNECTIONS',self.connections,'settings'))
        self.relayAction=Key('',self.toggleRelay)
        actions.addWidget(self.relayAction)
        box.addLayout(actions)
        self.relay.refresh()
        self.syncRelay()
        self.networkStatus()
    def toggleRelay(self):
        if self.relay.state=='off':self.ssh()
        else:self.relay.stop()
    def syncRelay(self):
        self.fitHeader()
        if self.relayAction is None:return
        state=self.relay.state
        button=self.relayAction
        button.iconName='play' if state=='off' else 'close'
        button.primary=state!='off'
        button.setEnabled(state!='stopping')
        button.setText({'off':'START SSH','authorized':'DISABLE SSH'}.get(state,self.relay.text()))
        if not self.busy and self.networkData:
            self.showNetwork()
    def showNetwork(self,notice=''):
        from statusviews import NetworkView
        devices,addresses=self.networkData
        detail=self.relay.details[self.relay.state]
        self.notify('\n\n'.join(filter(None,[notice,devices,addresses,'Live Linux SSH   /   '+detail])))
        if not notice:
            view=NetworkView()
            view.load(devices,addresses,detail)
            self.present(view)
    def restartRecovery(self):
        if self.busy:return
        box=PressDialog(self)
        box.setWindowTitle('Restart into Windows Recovery')
        layout=QVBoxLayout(box)
        layout.setContentsMargins(25,26,32,24)
        layout.setSpacing(14)
        layout.addWidget(label('WINDOWS RECOVERY',26,cream,True,True))
        note(layout,'Save your work. Keep this USB connected and have your BitLocker recovery key ready.')
        note(layout,'Windows Recovery is selected for the next USB boot only. If your PC starts from the internal disk first, choose this USB in the firmware boot menu.')
        buttons=row()
        cancel=Key('CANCEL',box.reject,'close')
        cancel.setDefault(True)
        cancel.setFocus()
        buttons.addWidget(cancel)
        reboot=Key('RESTART NOW',box.accept,'reload')
        reboot.setAutoDefault(False)
        buttons.addWidget(reboot)
        layout.addLayout(buttons)
        if box.exec():self.endSession('recovery')
    def power(self):
        if self.busy:return
        box=PressDialog(self)
        box.setWindowTitle('End live session')
        layout=QVBoxLayout(box)
        layout.setContentsMargins(25,26,32,24)
        layout.setSpacing(14)
        layout.addWidget(label('END LIVE SESSION',26,cream,True,True))
        layout.addWidget(label('Save your files on another drive before leaving.'))
        if self.hasRecovery():
            recovery=Key('RESTART INTO WINDOWS RECOVERY',lambda:box.done(3),'win')
            recovery.setAutoDefault(False)
            layout.addWidget(recovery)
        buttons=row()
        for name,kind,code in [('Restart','reload',1),('Power off','power',2)]:
            button=Key(name,lambda c=code:box.done(c),kind)
            button.setAutoDefault(False)
            buttons.addWidget(button)
        cancel=Key('Cancel',box.reject,'close')
        cancel.setDefault(True)
        cancel.setFocus()
        buttons.addWidget(cancel)
        layout.addLayout(buttons)
        action=box.exec()
        if action==3:return self.restartRecovery()
        if action in (1,2):self.endSession('reboot' if action==1 else 'poweroff')

def application():
    app=QApplication(['aridconsole']); app.setDesktopFileName('aridconsole');app.setStyle('Fusion')
    fields.install(app)
    for f in art.glob('*.ttf'):QFontDatabase.addApplicationFont(str(f))
    app.setFont(font(14))
    app.setStyleSheet("""
    QComboBox:focus,QLineEdit:focus,QPlainTextEdit:focus {border:1px solid #86ee76;}
    QDialog,QMenu,QMessageBox {background:#031c10;color:#f4f1d9;}
    QDialog QLabel {color:#f4f1d9;}
    QDialog QPushButton,QLineEdit,QComboBox,QAbstractItemView,QPlainTextEdit {background:#092c1a;color:#f4f1d9;border:1px solid #216c41;selection-color:#031c10;selection-background-color:#86ee76;padding:10px;}
    QComboBox {min-height:22px;background:#092c1a;color:#f4f1d9;border:1px solid #216c41;padding:8px 36px 8px 10px;}
    QComboBox::drop-down {subcontrol-origin:padding;subcontrol-position:top right;width:30px;border-left:1px solid #216c41;background:#0a311e;}
    QComboBox::down-arrow {image:url(ARID_DROPDOWN);width:16px;height:16px;}
    QComboBox::drop-down:hover {background:#216c41;}
    QComboBox QAbstractItemView {background:#092c1a;color:#f4f1d9;selection-background-color:#86ee76;selection-color:#031c10;border:1px solid #216c41;outline:0;}
    QScrollBar:horizontal {background:#031c10;height:10px;margin:0;}
    QScrollBar::handle:horizontal {background:#216c41;min-width:20px;}
    QScrollBar::add-line:horizontal,QScrollBar::sub-line:horizontal,QScrollBar::add-line:vertical,QScrollBar::sub-line:vertical {width:0;height:0;}
    QScrollBar::add-page,QScrollBar::sub-page {background:#031c10;}
    QDialog QPushButton:focus,QDialog QPushButton:hover {background:#86ee76;color:#031c10;}
    QPlainTextEdit {background:#062416;padding:14px;}
    QScrollBar:vertical {background:#031c10;width:10px;}
    QScrollBar::handle:vertical {background:#216c41;min-height:20px;}
    """.replace("ARID_DROPDOWN",(art/"dropdown.svg").as_posix()))
    return app
