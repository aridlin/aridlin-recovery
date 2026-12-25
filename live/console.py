#!/usr/bin/python
import sys, os, time, subprocess as sp, json, hashlib, shutil
from pathlib import Path
from PyQt6.QtWidgets import (QApplication,QWidget,QLabel,QHBoxLayout,QBoxLayout,QScrollArea,QFrame,QVBoxLayout,QStackedWidget,
    QPlainTextEdit,QComboBox,QMessageBox,QFileDialog,QInputDialog,QLineEdit)
from PyQt6.QtGui import QFontDatabase,QShortcut,QKeySequence,QPixmap
from PyQt6.QtCore import QProcess,QThread,pyqtSignal
from instruments import *
from globe import Globe
from authorization import AuthorizationDialog
from accountview import AccountMenu, account_layout
from results import AccountTiles, account_tiles, audit_rows, comparison, report
from pressdialog import PressDialog
from relay import RelaySwitch
import fields
import recovery_boot
base=Path(__file__).parent
runtime=Path('/run/arid')
media=runtime/'disc'
helper='/usr/local/bin/arid-helper'
def output(*args):
    try:return sp.check_output(args,stderr=sp.DEVNULL,text=True,timeout=4).strip()
    except (OSError,sp.SubprocessError):return ''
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
def msg(title,information):
    return QMessageBox.question(window,title,information,QMessageBox.StandardButton.Yes|QMessageBox.StandardButton.Cancel,QMessageBox.StandardButton.Cancel)==QMessageBox.StandardButton.Yes
class Verify(QThread):
    percent=pyqtSignal(float)
    result=pyqtSignal(str)
    def run(self):
        try:
            path=media/'boot/arid.sfs'
            total=path.stat().st_size
            sha=hashlib.sha256()
            with path.open('rb') as stream:
                while data:=stream.read(2**21):
                    sha.update(data)
                    self.percent.emit(stream.tell()/total)
            if sha.hexdigest()!=(base/'system.sha256').read_text().strip():raise ValueError('Checksum mismatch. Reflash the USB.')
            self.result.emit('System image verified   /   '+str(total//1048576)+' MiB\nSHA-256   '+sha.hexdigest())
        except Exception as e:self.result.emit(str(e))

class ReferenceHashes(QThread):
    result=pyqtSignal(str,str)
    def __init__(self,path):super().__init__();self.path=path
    def run(self):
        try:
            parent=base if (base/'offline').is_dir() else base.parent
            if str(parent) not in sys.path:sys.path.insert(0,str(parent))
            from offline.integrity import reference_hashes
            self.result.emit('',json.dumps(reference_hashes(self.path)))
        except Exception as e:self.result.emit(str(e),'')

class Console(Frame):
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
        self.relay=RelaySwitch(self,helper)
        head.addWidget(self.relay)
        self.relay.changed.connect(self.syncRelay)
        self.relayAction=None
        self.hud=label('',13,leaf,True);head.addWidget(self.hud)
        head.addSpacing(15);self.clock=label('',14,cream,True);head.addWidget(self.clock)
        terminal=Key('SHELL',self.terminal,'terminal',mini=True)
        terminal.setFixedWidth(104)
        terminal.setFocusPolicy(Qt.FocusPolicy.TabFocus)
        head.addWidget(terminal)
        QShortcut(QKeySequence('Ctrl+Alt+T'),self,activated=self.terminal)
        power=Key('POWER',self.power,'power',mini=True);power.setFocusPolicy(Qt.FocusPolicy.TabFocus);power.setFixedWidth(104);head.addWidget(power)
        self.headButtons = [terminal,power]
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
        self.actions=[('Drive check',self.disks,'disk'),('Files & imaging',self.files,'folder'),
                      ('Hardware',self.hardware,'chip'),('Network & SSH',self.network,'net'),
                      ('Windows tools',self.windows,'win')]
        for i,(name,fn,icon) in enumerate(self.actions,1):
            b=Key(name,fn,icon,'0'+str(i),i==1);nav.addWidget(b,3)
            QShortcut(QKeySequence(str(i)),self,activated=lambda a=fn:self.hot(a))
        nav.addSpacing(5)
        extras=[]
        for path, key, button in [
            ('Rookfall/rookfall', 'R', ('ROOKFALL', self.rook, 'rook')),
            ('Kalwer/kalwer', 'K', ('KALWER', self.kalwer, 'kalwer')),
        ]:
            if os.access(media/path, os.X_OK):
                extras.append(button)
                QShortcut(QKeySequence(key), self, activated=lambda f=button[1]: self.hot(f))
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
    def fitHeader(self):
        w=self.width()-(206 if self.relay.state!='off' else 0)
        self.brandName.setVisible(w>=470)
        self.clock.setVisible(w>=570)
        self.hud.setVisible(w>=380)
        for button in self.headButtons:
            button.setFixedWidth(44 if w<630 else 104)
            button.setText('' if w<630 else button.accessibleName())
    def fitPageTitle(self):
        available=max(492,self.width()-self.pad*2-12)-266
        size=min(32 if self.compact else 44,int(available/(.68*len(self.pageTitle.text()))))
        self.pageTitle.setFont(font(max(18,size),True,True))
    def hot(self,f):
        if self.deck.currentIndex()==0:f()
    def updateStats(self):
        fields={k.split(':')[0]:int(k.split()[1]) for k in Path('/proc/meminfo').read_text().splitlines() if k.startswith(('MemTotal','MemAvailable'))}
        total=fields['MemTotal'];used=total-fields['MemAvailable'];self.ram.set(used/total)
        self.amount.setText(f'{used/1048576:.1f} / {total/1048576:.1f} GiB')
        t=int(float(Path('/proc/uptime').read_text().split()[0]))
        self.uptime.setText(f'UP  {t//3600:02d}:{(t//60)%60:02d}')
        self.clock.setText(time.strftime('%H:%M'))
        self.mode.setText(('UEFI' if Path('/sys/firmware/efi').exists() else 'BIOS')+'   /   '+os.environ.get('XDG_CURRENT_DESKTOP','Linux').upper()+'    ')
        connected=any(x.read_text().strip()=='up' for x in Path('/sys/class/net').glob('*/operstate') if x.parent.name!='lo')
        self.hud.setText('LINK UP' if connected else 'OFFLINE')
        self.relay.refresh()
    def slide(self,n):
        if n==0:PressReveal(self.deck)
        self.deck.setCurrentIndex(n)
    def back(self):
        if not self.busy and self.deck.currentIndex(): self.slide(0)
    def page(self,heading, *, split=False):
        PressReveal(self.deck)
        self.relayAction=None
        while self.container.count():
            it=self.container.takeAt(0)
            if it.widget():it.widget().deleteLater()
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
        box.addLayout(top)
        controls=QWidget();self.control=controls
        group=QVBoxLayout(controls);group.setContentsMargins(0,0,0,0);group.setSpacing(9 if self.compact else 15)
        box.addWidget(controls, int(split))
        self.bar=Meter()
        self.readout=QPlainTextEdit();self.readout.setReadOnly(True);self.readout.setMaximumBlockCount(0 if split else 400)
        self.display=QStackedWidget()
        self.display.addWidget(self.readout)
        if not split:
            box.addWidget(self.bar)
            box.addWidget(self.display,1)
        self.slide(1)
        back.setFocus()
        return group
    def busyState(self,on):
        self.busy=on;self.control.setEnabled(not on);self.bar.set(-1 if on else 0)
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

    def task(self,cmd,title,callback=None,data=None):
        if self.busy:return
        self.busyState(True);self.notify(title)
        p=QProcess(self);self.proc=p;p.setProcessChannelMode(QProcess.ProcessChannelMode.MergedChannels)
        renderer={'accounts-list':lambda text:account_tiles(text,self.changeAccount), 'accounts-audit':audit_rows,
                  'accounts-verify':comparison}.get(cmd[2]) if len(cmd)>2 and cmd[1]==helper else None
        check=len(cmd)>2 and cmd[1:3]==[helper,'check']
        self.buf=bytearray()
        def output_ready():
            self.buf.extend(bytes(p.readAllStandardOutput()))
            if renderer or check or (len(cmd)>2 and cmd[2] in ('ntfs-status','ntfs-inspect')):return
            self.notify(title+'\n\n'+self.buf.decode(errors='replace'))
            self.readout.verticalScrollBar().setValue(self.readout.verticalScrollBar().maximum())
        def done(code,status):
            output_ready()
            self.busyState(False)
            text=self.buf.decode(errors='replace').strip()
            self.notify(title+'\n\n'+text)
            ok=code==0 and status==QProcess.ExitStatus.NormalExit
            if check and status==QProcess.ExitStatus.NormalExit and text.startswith('Read only   /   '):
                from checkview import CheckView
                self.present(CheckView(text))
            if ok:
                self.bar.set(1)
                if renderer:self.present(renderer(text))
                if callback:callback(text)
            else:self.readout.appendPlainText('Review the result above. Exit code '+str(code))
        def error(err):
            if err==QProcess.ProcessError.FailedToStart:
                self.busyState(False);self.notify(p.errorString())
        p.readyReadStandardOutput.connect(output_ready);p.finished.connect(done);p.errorOccurred.connect(error)
        p.start(cmd[0],cmd[1:])
        if data is not None:p.write(data)
        p.closeWriteChannel()
    def terminal(self):
        from terminal import open_shell
        open_shell(self,Path.home())

    def external(self,*args):
        p=QProcess(self);self.jobs.append(p)
        p.setProcessChannelMode(QProcess.ProcessChannelMode.MergedChannels)
        p.errorOccurred.connect(lambda _:QMessageBox.warning(self,'Launch error',p.errorString()))
        def finished(code):
            if code and code!=15:
                reason=bytes(p.readAllStandardOutput()).decode(errors='replace')[-650:]
                QMessageBox.warning(self,'Could not complete '+Path(args[0]).name,reason or 'Application closed unexpectedly.')
            self.jobs.remove(p);p.deleteLater()
        p.finished.connect(finished);p.start(args[0],list(args[1:]))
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
        options.addWidget(Key('NTFS TOOLS',self.ntfs,'win',mini=True))
        box.addLayout(options)
        choose=row();self.vol=QComboBox();self.vol.setMinimumWidth(120);self.vol.setSizeAdjustPolicy(QComboBox.SizeAdjustPolicy.AdjustToMinimumContentsLengthWithIcon)
        choose.addWidget(self.vol,1);refresh=Key('RESCAN',self.rescan,'reload',mini=True);refresh.setFixedWidth(116);choose.addWidget(refresh);box.addLayout(choose)
        rail(box,('CHECK VOLUME',self.inspect,'verify','',True),('OPEN READ ONLY',self.browse,'folder'),('DISKS',lambda:self.external('gnome-disks'),'disk'))
        self.vol.currentIndexChanged.connect(self.explain);self.rescan()
    def rescan(self):
        accounts=self.vol.property('accountsOnly')
        ntfs=self.vol.property('ntfsOnly')
        self.vol.clear()
        if not (runtime/'device').is_file():return self.notify('Boot the recovery USB to inspect drives.')
        boot=(runtime/'device').read_text().strip()
        items=json.loads(output('lsblk','-Jlp','-o','PATH,TYPE,FSTYPE,LABEL,SIZE,PKNAME,MOUNTPOINTS') or '{}')
        for d in items.get('blockdevices',[]):
            if d['path']==boot or d['pkname']==boot or d['type'] not in ['disk','part','crypt','lvm']:continue
            if (accounts or ntfs) and (d['fstype']!='ntfs' or any(d['mountpoints'])):continue
            if d['fstype'] not in ('ntfs','ext2','ext3','ext4','vfat','exfat','btrfs','xfs'):continue
            self.vol.addItem('    '.join([d['path'],d['label'] or 'Untitled',d['fstype'].upper(),d['size']])+('   MOUNTED' if any(d['mountpoints']) else ''),d)
        if ntfs:return self.ntfsHint()
        if accounts:
            return self.accountHint()
        self.explain()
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
        from ntfs_repair import TARGETS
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
    def prepareWindows(self):
        from ntfs_ui import FollowupSheet
        dev=self.accountVolume()
        if not dev:return
        def configure(text):
            try:state=json.loads(text)
            except ValueError:return
            sheet=FollowupSheet(self,state)
            self.ntfsHint()
            if sheet.exec():
                request=json.dumps(dict(state=state,**sheet.choices())).encode()
                self.task(['pkexec',helper,'ntfs-bat',dev['path']],'Writing Windows follow-up',
                          lambda _:self.present(report([('ARIDLOG   /   Prepare-NTFS.bat','Run as administrator in the selected Windows installation.',leaf)])),request)
        self.task(['pkexec',helper,'ntfs-status',dev['path']],'Checking NTFS state',configure)
    def reviewBoot(self):
        from ntfs_ui import SourceSheet,accept_risk
        dev=self.accountVolume()
        if not dev:return
        def reviewed(text):
            try:review=json.loads(text)
            except ValueError:return
            self.present(report([('ORIGINAL FILE',review['name'],leaf),('SHA-256',review['old'],mint),
                                 ('NTFS','Dirty flag set' if review['dirty'] else 'Dirty flag clear',mint),
                                 ('SESSION',review['sleep'],mint)]))
            sheet=SourceSheet(self,review)
            if not sheet.exec():return
            dirty=review['dirty'] or review['unclean']
            discard=review['discard']
            if dirty and not accept_risk(self,'Unclean NTFS volume',
                'NTFS recovery may clear the Windows journal. Pending changes can be lost and files can become inconsistent, even if the replacement fails. Run CHKDSK in Windows afterward.','ALLOW RECOVERY'):return
            if discard and not accept_risk(self,'Hibernated Windows',
                'Continuing deletes the hibernation file. Unsaved work and the entire saved session will be permanently lost, even if the repair fails.','DISCARD SESSION'):return
            summary=f"Replace {review['name']} on {review['path']} in place. The existing file will be backed up as .bak. A wrong file can prevent Windows from starting."
            if not AuthorizationDialog(self,summary).exec():return
            request=dict(review=review,name=review['name'],recover=dirty,discard=discard,new=sheet.sha)
            payload=json.dumps(request).encode()+b'\n'+sheet.data
            self.task(['pkexec',helper,'ntfs-repair',dev['path']],'Replacing boot file',
                      lambda _:self.present(report([('VERIFIED',review['name'],leaf),('BACKUP',review['name']+'.bak',mint),
                                                     ('NEXT','Run CHKDSK in Windows to check the volume.',cream)])),payload)
        self.task(['pkexec',helper,'ntfs-inspect',dev['path']],'Inspecting boot file',reviewed,
                  json.dumps(dict(name=self.bootFile.currentText())).encode()+b'\n')
    def inspect(self):
        d=self.vol.currentData()
        if d:self.task(['pkexec',helper,'check',d['path']],'Checking   /   '+d['path'],
                       data=json.dumps(dict(latest=self.latest.isChecked(),archive=self.archive.isChecked())).encode())
    def browse(self):
        d=self.vol.currentData()
        if d:self.task(['pkexec',helper,'browse',d['path']],'Mounting read only',lambda out:self.external(sys.executable,str(base/'files.py'),out.splitlines()[-1]))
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
        rail(box,('FILES',lambda:self.external(sys.executable,str(base/'files.py')),'folder','',True),('DISK IMAGES',lambda:self.external('gnome-disks'),'disk'),('GPARTED',self.partitionEditor,'chip'))
        self.instructions('FILES\nCopy recovered files to a different physical disk. The live home folder is cleared on shutdown.\n\nDISK IMAGES\nSelect the source in Disks and choose Create Disk Image from the drive menu. Use a different drive for the image.\n\nGPARTED\nReview the target and pending operations before applying partition changes.')
    def partitionEditor(self):
        boot=(runtime/"device").read_text().strip()
        disks=[s.split()[0] for s in output("lsblk","-dnpo","PATH,TYPE").splitlines() if s.endswith("disk") and s.split()[0]!=boot]
        if disks:self.external("gparted",*disks)
        else:self.notify("No other disks found. The boot disk is excluded.")
    def hardware(self):
        box=self.page('Hardware')
        rail(box,('DRIVE HEALTH',lambda:self.external('/usr/local/bin/arid-smart'),'disk'),('VERIFY LIVE IMAGE',self.verify,'verify'),('REFRESH',self.inventory,'reload'))
        self.inventory()
    def inventory(self):
        from statusviews import HardwareView
        pci=output('lspci')
        lines=pci.splitlines()
        disks=output('lsblk','-J','-d','-e','7,11','-o','NAME,MODEL,SIZE,TRAN,ROTA')
        usb=output('lsusb')
        self.notify('KERNEL   '+os.uname().release+'\n\n'+'\n'.join(x for x in lines if any(s in x for s in ['VGA','3D controller','Display','Ethernet','Network','Non-Volatile','SATA']))+'\n\n'+disks+'\n\n'+usb)
        view=HardwareView()
        view.load(os.uname().release,pci,disks,usb)
        self.present(view)
    def verify(self):
        self.busyState(True);self.notify('Verifying Linux system image…');self.thread=Verify()
        def step(v):
            self.bar.set(v);self.notify('Verifying Linux system image    '+str(int(v*100))+'%')
        def end(t):
            self.busyState(False);self.notify(t)
            if t.startswith('System image verified'):self.bar.set(1)
            from checkview import VerifyView
            self.present(VerifyView(t))
        self.thread.percent.connect(step);self.thread.result.connect(end);self.thread.start()
    def windows(self):
        box=self.page('Windows tools')
        if recovery_boot.available(runtime):
            box.addWidget(Key('RESTART INTO WINDOWS RECOVERY',self.restartRecovery,'win','',True))
        note(box,'In Windows, open Recovery.exe on ARIDTOOLS with administrator approval.')
        rail(box,('OPEN TOOLS',lambda:self.partition('3','ARIDTOOLS'),'win'),('OPEN REPORTS',lambda:self.partition('4','ARIDLOG'),'folder'),('NTFS TOOLS',self.ntfs,'disk'),('OFFLINE ACCOUNTS',self.accounts,'win'))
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
    def changeAccount(self,selected=None):
        item=self.accountVolume()
        if not item:return
        # Use only the selection from the current inspection. Changing volume
        # or running another task removes its panel along with the selection.
        tiles=self.display.currentWidget().findChild(AccountTiles)
        if selected is not None and (tiles is None or selected!=tiles.selected_user()):return
        if tiles is not None:selected=tiles.selected_user()
        choices={'Enable account':'enable-account','Disable account':'disable-account',
                 'Add to Administrators':'add-administrator','Remove from Administrators':'remove-administrator'}
        index=AccountMenu(self,choices,self.vol.currentText(),selected).exec()
        if not index:return
        choice=list(choices)[index-1]
        if selected:
            rid,name=int(selected[0],16),selected[1]
        else:
            rid,ok=QInputDialog.getText(self,'Change account','Account RID in hexadecimal (from List accounts)')
            if not ok:return
            try: rid=int(rid.strip(),16)
            except ValueError:return self.notify('Enter the hexadecimal RID shown in List accounts.')
            name,ok=QInputDialog.getText(self,'Change account','Account name (exactly as listed)')
            if not ok:return
        backup=QFileDialog.getExistingDirectory(self,'Select a folder on a separate backup drive','/run/media/live')
        if not backup:return
        detail=(f'{choice} for {name} (RID {rid:08X}) on {item["path"]}. A verified backup will be saved in {backup}. '
                'Fully shut down Windows with hibernation disabled first. Changes to group membership affect access and permissions.')
        if AuthorizationDialog(self,detail).exec():
            data=json.dumps({'operation':choices[choice],'rid':rid,'name':name,'backup':backup}).encode()
            self.task(['pkexec',helper,'accounts-change',item['path']],'Changing account',data=data)
    def rollbackAccount(self):
        item=self.accountVolume()
        if not item:return
        backup=QFileDialog.getExistingDirectory(self,'Select the arid-backup folder','/run/media/live')
        if not backup:return
        detail=f'Restore the account database from {backup} to {item["path"]}. This is allowed only if the database and registry logs still match the recorded change.'
        if AuthorizationDialog(self,detail).exec():
            self.task(['pkexec',helper,'accounts-rollback',item['path']],'Restoring account database',data=json.dumps({'backup':backup}).encode())
    def accountAudit(self):
        if AuthorizationDialog(self,'Show inspection times, volume identifiers and outcomes for this live session. The audit expires at shutdown.').exec():
            self.task(['pkexec',helper,'accounts-audit'],'Offline inspection audit')
    def listAccounts(self):
        item=self.vol.currentData()
        if not item or item['fstype']!='ntfs' or any(item['mountpoints']):
            return self.notify('Select an unlocked, unmounted Windows NTFS volume.')
        dialog=AuthorizationDialog(self,'The selected volume will be mounted read only to list local account names.')
        if dialog.exec(): self.task(['pkexec',helper,'accounts-list',item['path']],'Reading local accounts')
    def compareAccessibility(self):
        item=self.vol.currentData()
        if not item or item['fstype']!='ntfs' or any(item['mountpoints']):
            return self.notify('Select an unlocked, unmounted Windows NTFS volume.')
        dialog=AuthorizationDialog(self,'The Windows volume will be mounted read only. Select an independently trusted System32 reference from the same Windows build and update level. A match proves equality, not authenticity.')
        if not dialog.exec():return
        reference=QFileDialog.getExistingDirectory(self,'Select trusted reference System32','/run/media/live')
        if not reference:return
        self.busyState(True);self.notify('Reading the reference files...')
        self.thread=ReferenceHashes(reference)
        def finish(error,payload):
            self.busyState(False)
            if error:return self.notify('Could not read the reference files: '+error)
            self.task(['pkexec',helper,'accounts-verify',item['path']],'Comparing accessibility files',data=payload.encode())
        self.thread.result.connect(finish);self.thread.start()
    def partition(self,n,expected):
        dev=(runtime/'device').read_text().strip()
        dev+=('p' if dev[-1].isdigit() else '')+n
        if output('lsblk','-dno','LABEL',dev)!=expected:return self.notify('This volume requires a raw USB flash.')
        here=lambda:output('lsblk','-dno','MOUNTPOINT',dev)
        if here():return self.external(sys.executable,str(base/'files.py'),here())
        self.task(['udisksctl','mount','-b',dev,'-o','ro'],'Viewing '+expected+' read only. Unmount in Disks when finished.',lambda _:self.external(sys.executable,str(base/'files.py'),here()))
    def network(self):
        box=self.page('Network & SSH')
        self.networkData=None
        note(box,'SSH access is limited to the live Linux relay account. Rebooting removes the key. Windows stays unchanged.')
        actions=row()
        actions.addWidget(Key('WI-FI',self.wifi,'net'))
        actions.addWidget(Key('CONNECTIONS',lambda:self.external('nm-connection-editor'),'settings'))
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
    def networkStatus(self,notice=''):
        self.networkData=None
        self.relay.refresh()
        self.networkData=(output('nmcli','-t','--escape','yes','-f','DEVICE,TYPE,STATE,CONNECTION','device','status'),
                          output('ip','-br','address'))
        self.showNetwork(notice)
    def showNetwork(self,notice=''):
        from statusviews import NetworkView
        devices,addresses=self.networkData
        detail=self.relay.details[self.relay.state]
        self.notify('\n\n'.join(filter(None,[notice,devices,addresses,'Live Linux SSH   /   '+detail])))
        if not notice:
            view=NetworkView()
            view.load(devices,addresses,detail)
            self.present(view)
    def wifi(self):
        names=[x for x in output('nmcli','-t','--escape','no','-f','SSID','device','wifi','list').splitlines() if x]
        if not names:return self.notify('No visible networks. Check your wireless adapter or use Connections.')
        name,ok=QInputDialog.getItem(self,'Wi-Fi','Network',list(dict.fromkeys(names)),0,False)
        if ok:
            pwd,ok=QInputDialog.getText(self,'Wi-Fi',name+'   /   Password (blank for open)',QLineEdit.EchoMode.Password)
            if ok:self.task(['nmcli','--ask','device','wifi','connect',name],'Connecting…',lambda _:self.networkStatus(),(pwd+'\n').encode())
    def ssh(self):
        path,_=QFileDialog.getOpenFileName(self,'Trusted public key','/run/media/live','Public keys (*.pub)')
        if not path:return
        try:
            with open(path,'rb') as f:key=f.read(8193)
            if len(key)>8192 or not key.startswith((b'ssh-',b'ecdsa-')):raise ValueError('Select a public key.')
            fp=sp.check_output(['ssh-keygen','-lf','-'],input=key,stderr=sp.DEVNULL).decode().strip()
            if msg('Allow live Linux SSH?',fp+'\n\nAllow this key to sign in as relay until you disable SSH or reboot?'):
                self.task(['pkexec',helper,'ssh-on'],'Starting live Linux SSH',self.networkStatus,key)
        except Exception as err: QMessageBox.warning(self,'Public key',str(err))
    def rook(self): self.external('/usr/local/bin/arid-rookfall')
    def kalwer(self):self.external('/run/arid/disc/Kalwer/kalwer')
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
        if box.exec():self.external('pkexec',helper,'restart-recovery')
    def power(self):
        if self.busy:return
        box=PressDialog(self)
        box.setWindowTitle('End live session')
        layout=QVBoxLayout(box)
        layout.setContentsMargins(25,26,32,24)
        layout.setSpacing(14)
        layout.addWidget(label('END LIVE SESSION',26,cream,True,True))
        layout.addWidget(label('Save your files on another drive before leaving.'))
        if recovery_boot.available(runtime):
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
        if action in (1,2):self.external('systemctl','reboot' if action==1 else 'poweroff')
    def closeEvent(self,event):
        event.ignore();self.back()

app=QApplication(['aridconsole']); app.setDesktopFileName('aridconsole');app.setStyle('Fusion')
fields.install(app)
for f in art.glob('*.ttf'):QFontDatabase.addApplicationFont(str(f))
app.setFont(font(14))
app.setStyleSheet("""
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
""".replace("ARID_DROPDOWN",str(art/"dropdown.svg")))
window=Console()
if os.environ.get('XDG_SESSION_TYPE')=='x11': window.setWindowFlag(Qt.WindowType.FramelessWindowHint)
if QApplication.platformName().startswith('wayland'):window.show()
else:window.showMaximized()
window.setFocus()
app.exec()
