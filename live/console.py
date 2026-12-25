#!/usr/bin/python
import sys, os, time, subprocess as sp, json, hashlib, shutil
from pathlib import Path
from PyQt6.QtWidgets import (QApplication,QWidget,QLabel,QHBoxLayout,QVBoxLayout,QStackedWidget,
    QPlainTextEdit,QComboBox,QMessageBox,QFileDialog,QInputDialog,QLineEdit,QGraphicsOpacityEffect)
from PyQt6.QtGui import QFontDatabase,QShortcut,QKeySequence,QPixmap
from PyQt6.QtCore import QProcess,QThread,pyqtSignal,QPropertyAnimation,QEasingCurve
from instruments import *
from globe import Globe
from authorization import AuthorizationDialog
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
        self.busy=False;self.jobs=[];self.lastpage=0
        area=QApplication.primaryScreen().availableGeometry()
        self.compact=area.height()<700 or area.width()<990
        self.pad=max(32,min(110,area.width()//18))
        shell=QVBoxLayout(self); shell.setContentsMargins(self.pad,13,self.pad,13);shell.setSpacing(0)
        head=row(13);head.addSpacing(max(0,85-self.pad))
        head.addWidget(label('ARIDLIN',20,cream,True,True));head.addStretch()
        self.hud=label('',13,leaf,True);head.addWidget(self.hud)
        head.addSpacing(15);self.clock=label('',14,cream,True);head.addWidget(self.clock)
        power=Key('POWER',self.power,'power',mini=True);power.setFocusPolicy(Qt.FocusPolicy.TabFocus);power.setFixedWidth(104);head.addWidget(power)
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
        right.addWidget(Globe(),1)
        shell.addSpacing(37)
        foot=row(14);foot.addWidget(label('RAM',12,mint,True))
        self.ram=Meter();self.ram.setFixedWidth(128);foot.addWidget(self.ram)
        self.amount=label('',12,mint);foot.addWidget(self.amount);foot.addStretch()
        self.mode=label('',12,mint);foot.addWidget(self.mode)
        self.uptime=label('',12,leaf,True);foot.addWidget(self.uptime)
        shell.addLayout(foot);shell.addSpacing(5)
        self.detail=QWidget();self.deck.addWidget(self.detail)
        self.container=QVBoxLayout(self.detail);self.container.setContentsMargins(0,14,0,4)
        self.container.setSpacing(10)
        self.anim=QPropertyAnimation(self.deck,b'pos',self)
        self.timer=QTimer(self);self.timer.timeout.connect(self.updateStats);self.timer.start(2000)
        self.updateStats()
        QShortcut(QKeySequence('Escape'),self,activated=self.back)
        QShortcut(QKeySequence('Alt+Left'),self,activated=self.back)
    def resizeEvent(self,e):
        super().resizeEvent(e)
        if hasattr(self,'title'):
            self.title.setFont(font(min(104,max(34,int((self.width()-self.pad*2-18)*.075)),int(self.height()*.097)),True,True))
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
        self.hud.setText(('SSH  /  ' if Path('/run/arid.authorized').exists() else '')+('LINK UP' if connected else 'OFFLINE'))
    def slide(self,n):
        self.anim.stop();self.deck.setCurrentIndex(n)
        pos=self.layout().itemAt(2).geometry().topLeft()
        self.anim.setDuration(205);self.anim.setEasingCurve(QEasingCurve.Type.OutCubic)
        self.anim.setStartValue(pos+type(pos)(40 if n else -40,0));self.anim.setEndValue(pos);self.anim.start()
    def back(self):
        if not self.busy and self.deck.currentIndex(): self.slide(0)
    def page(self,heading):
        while self.container.count():
            it=self.container.takeAt(0)
            if it.widget():it.widget().deleteLater()
        body=QWidget();self.container.addWidget(body)
        box=QVBoxLayout(body);box.setContentsMargins(0,0,0,0);box.setSpacing(9 if self.compact else 15)
        top=row();top.addWidget(label(heading.upper(),32 if self.compact else 44,cream,True,True))
        top.addStretch()
        back=Key('BACK',self.back,'back',mini=True);back.setFixedWidth(105);top.addWidget(back)
        box.addLayout(top)
        controls=QWidget();self.control=controls
        group=QVBoxLayout(controls);group.setContentsMargins(0,0,0,0);group.setSpacing(9 if self.compact else 15)
        box.addWidget(controls)
        self.bar=Meter();box.addWidget(self.bar)
        self.readout=QPlainTextEdit();self.readout.setReadOnly(True);self.readout.setMaximumBlockCount(400)
        box.addWidget(self.readout,1)
        self.slide(1)
        back.setFocus()
        return group
    def busyState(self,on):
        self.busy=on;self.control.setEnabled(not on);self.bar.set(-1 if on else 0)
    def notify(self,t):
        self.readout.setPlainText(t)
    def task(self,cmd,title,callback=None,data=None):
        if self.busy:return
        self.busyState(True);self.notify(title)
        p=QProcess(self);self.proc=p;p.setProcessChannelMode(QProcess.ProcessChannelMode.MergedChannels)
        self.buf=''
        def output_ready():
            self.buf+=bytes(p.readAllStandardOutput()).decode(errors='replace')
            self.notify(title+'\n\n'+self.buf)
            self.readout.verticalScrollBar().setValue(self.readout.verticalScrollBar().maximum())
        def done(code,status):
            self.busyState(False)
            if code==0 and status==QProcess.ExitStatus.NormalExit:
                self.bar.set(1)
                if callback:callback(self.buf.strip())
            else:self.readout.appendPlainText('Review the result above. Exit code '+str(code))
        def error(err):
            if err==QProcess.ProcessError.FailedToStart:
                self.busyState(False);self.notify(p.errorString())
        p.readyReadStandardOutput.connect(output_ready);p.finished.connect(done);p.errorOccurred.connect(error)
        p.start(cmd[0],cmd[1:])
        if data:p.write(data)
        p.closeWriteChannel()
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
        note(box,'Select an unmounted volume. The check reads the source and saves results to ARIDLOG on the USB.')
        choose=row();self.vol=QComboBox();self.vol.setMinimumWidth(120);self.vol.setSizeAdjustPolicy(QComboBox.SizeAdjustPolicy.AdjustToMinimumContentsLengthWithIcon)
        choose.addWidget(self.vol,1);refresh=Key('RESCAN',self.rescan,'reload',mini=True);refresh.setFixedWidth(116);choose.addWidget(refresh);box.addLayout(choose)
        rail(box,('CHECK VOLUME',self.inspect,'verify','',True),('OPEN READ ONLY',self.browse,'folder'),('DISKS',lambda:self.external('gnome-disks'),'disk'))
        self.vol.currentIndexChanged.connect(self.explain);self.rescan()
    def rescan(self):
        accounts=self.vol.property('accountsOnly')
        self.vol.clear()
        if not (runtime/'device').is_file():return self.notify('Boot the recovery USB to inspect drives.')
        boot=(runtime/'device').read_text().strip()
        items=json.loads(output('lsblk','-Jlp','-o','PATH,TYPE,FSTYPE,LABEL,SIZE,PKNAME,MOUNTPOINTS') or '{}')
        for d in items.get('blockdevices',[]):
            if d['path']==boot or d['pkname']==boot or d['type'] not in ['disk','part','crypt','lvm']:continue
            if accounts and (d['fstype']!='ntfs' or any(d['mountpoints'])):continue
            if d['fstype'] not in ('ntfs','ext2','ext3','ext4','vfat','exfat','btrfs','xfs'):continue
            self.vol.addItem('    '.join([d['path'],d['label'] or 'Untitled',d['fstype'].upper(),d['size']])+('   MOUNTED' if any(d['mountpoints']) else ''),d)
        if accounts:
            return self.notify('List accounts before choosing an operation. Changes require a fully shut down Windows installation and a separate backup drive.' if self.vol.count() else 'No available Windows volume. Unlock BitLocker or unmount the NTFS volume in Disks, then rescan.')
        self.explain()
    def explain(self):
        d=self.vol.currentData()
        if not d:return self.notify('No supported volumes found. Use Disks to inspect partition tables or unlock encrypted volumes, then rescan.')
        if any(d['mountpoints']):return self.notify('Unmount this volume in Disks before checking it, then rescan.')
        self.notify(('The NTFS probe checks basic consistency. Run CHKDSK in Windows for a complete check.' if d['fstype']=='ntfs' else 'Ready for a read-only '+d['fstype'].upper()+' filesystem check.')+'\n\nIf the disk is failing, make an image before checking it.')
    def inspect(self):
        d=self.vol.currentData()
        if d:self.task(['pkexec',helper,'check',d['path']],'Checking   /   '+d['path'])
    def browse(self):
        d=self.vol.currentData()
        if d:self.task(['pkexec',helper,'browse',d['path']],'Mounting read only',lambda out:self.external('thunar',out.splitlines()[-1]))
    def files(self):
        box=self.page('Files & imaging')
        note(box,'To copy from a source without writing to it, choose Drive check and Open read only first.')
        rail(box,('FILES',lambda:self.external('thunar'),'folder','',True),('DISK IMAGES',lambda:self.external('gnome-disks'),'disk'),('GPARTED',self.partitionEditor,'chip'))
        self.notify('FILES\nCopy recovered files to a different physical disk. The live home folder is cleared on shutdown.\n\nDISK IMAGES\nSelect the source in Disks and choose Create Disk Image from the drive menu. Use a different drive for the image.\n\nGPARTED\nReview the target and pending operations before applying partition changes.')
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
        lines=output('lspci').splitlines()
        self.notify('KERNEL   '+os.uname().release+'\n\n'+'\n'.join(x for x in lines if any(s in x for s in ['VGA','3D controller','Display','Ethernet','Network','Non-Volatile','SATA']))+'\n\n'+output('lsblk','-d','-e','7,11','-o','NAME,MODEL,SIZE,TRAN,ROTA')+'\n\n'+output('lsusb'))
    def verify(self):
        self.busyState(True);self.thread=Verify()
        def step(v):
            self.bar.set(v);self.notify('Verifying Linux system image    '+str(int(v*100))+'%')
        def end(t):
            self.busyState(False);self.notify(t)
            if t.startswith('System image verified'):self.bar.set(1)
        self.thread.percent.connect(step);self.thread.result.connect(end);self.thread.start()
    def windows(self):
        box=self.page('Windows tools')
        note(box,'Boot Windows and open ARIDTOOLS in Explorer. Recovery.exe needs approval from an administrator.')
        rail(box,('OPEN TOOLS',lambda:self.partition('3','ARIDTOOLS'),'win'),('OPEN REPORTS',lambda:self.partition('4','ARIDLOG'),'folder'),('OFFLINE ACCOUNTS',self.accounts,'win'))
        self.notify('RECOVERY.EXE   /   ARIDTOOLS\nInspect a drive with CHKDSK, request a restart check, reset a local password or promote a local user. A reset can make encrypted files inaccessible.\n\nINSTALL.EXE   /   ARIDTOOLS\nChoose offline installers and any bundled portable apps. For firmware settings, run Restart-to-UEFI.bat as administrator.\n\nNEXT.TXT   /   ARIDLOG\nRead the latest follow-up here after a drive check. Dated reports keep earlier results.\n\nLocked out? Use the sign-in recovery options or hold Shift while selecting Restart. Have the BitLocker recovery key ready.')
    def accounts(self):
        box=self.page('Offline Windows accounts')
        note(box,'Select an unlocked, unmounted Windows NTFS volume. Account changes need a separate mounted backup drive and a fully shut down Windows installation.')
        choose=row();self.vol=QComboBox();self.vol.setMinimumWidth(120)
        self.vol.setSizeAdjustPolicy(QComboBox.SizeAdjustPolicy.AdjustToMinimumContentsLengthWithIcon)
        self.vol.setProperty('accountsOnly',True)
        choose.addWidget(self.vol,1);refresh=Key('RESCAN',self.rescan,'reload',mini=True);refresh.setFixedWidth(116);choose.addWidget(refresh);box.addLayout(choose)
        rail(box,('LIST ACCOUNTS',self.listAccounts,'verify','',True),('COMPARE ACCESSIBILITY',self.compareAccessibility,'verify'))
        rail(box,('CHANGE ACCOUNT',self.changeAccount,'win'),('ROLL BACK',self.rollbackAccount,'reload'),('SESSION AUDIT',self.accountAudit,'verify'))
        self.rescan()
    def accountVolume(self):
        item=self.vol.currentData()
        if not item or item['fstype']!='ntfs' or any(item['mountpoints']):
            self.notify('Select an unlocked, unmounted Windows NTFS volume.');return None
        return item
    def changeAccount(self):
        item=self.accountVolume()
        if not item:return
        choices={'Enable account':'enable-account','Disable account':'disable-account',
                 'Add to Administrators':'add-administrator','Remove from Administrators':'remove-administrator'}
        choice,ok=QInputDialog.getItem(self,'Change account','Operation',list(choices),0,False)
        if not ok:return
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
        if here():return self.external('thunar',here())
        self.task(['udisksctl','mount','-b',dev,'-o','ro'],'Viewing '+expected+' read only. Eject in Files when finished.',lambda _:self.external('thunar',here()))
    def network(self):
        box=self.page('Network & SSH')
        note(box,'SSH is off by default. Import a trusted public key for the unprivileged relay account until shutdown.')
        rail(box,('WI-FI',self.wifi,'net'),('CONNECTIONS',lambda:self.external('nm-connection-editor')),('START SSH',self.ssh),('STOP SSH',lambda:self.task(['pkexec',helper,'ssh-off'],'Stopping SSH')))
        self.notify(self.nettext())
    def nettext(self):
        return output('nmcli','device','status')+'\n\n'+output('ip','-br','address')+'\n\n'+('SSH active   /   relay@<address>' if Path('/run/arid.authorized').exists() else 'SSH off')
    def wifi(self):
        names=[x for x in output('nmcli','-t','--escape','no','-f','SSID','device','wifi','list').splitlines() if x]
        if not names:return self.notify('No visible networks. Check your wireless adapter or use Connections.')
        name,ok=QInputDialog.getItem(self,'Wi-Fi','Network',list(dict.fromkeys(names)),0,False)
        if ok:
            pwd,ok=QInputDialog.getText(self,'Wi-Fi',name+'   /   Password (blank for open)',QLineEdit.EchoMode.Password)
            if ok:self.task(['nmcli','--ask','device','wifi','connect',name],'Connecting…',lambda _:self.notify(self.nettext()),(pwd+'\n').encode())
    def ssh(self):
        path,_=QFileDialog.getOpenFileName(self,'Trusted public key','/run/media/live','Public keys (*.pub)')
        if not path:return
        try:
            with open(path,'rb') as f:key=f.read(8193)
            if len(key)>8192 or not key.startswith((b'ssh-',b'ecdsa-')):raise ValueError('Select a public key.')
            fp=sp.check_output(['ssh-keygen','-lf','-'],input=key,stderr=sp.DEVNULL).decode().strip()
            if msg('Allow network access?',fp+'\n\nAllow this key to sign in as relay for this boot?'):
                self.task(['pkexec',helper,'ssh-on'],'Starting SSH',lambda out:self.notify(out+'\n\n'+self.nettext()),key)
        except Exception as err: QMessageBox.warning(self,'Public key',str(err))
    def rook(self): self.external('/usr/local/bin/arid-rookfall')
    def kalwer(self):self.external('/run/arid/disc/Kalwer/kalwer')
    def power(self):
        if self.busy:return
        box=QMessageBox(self);box.setWindowTitle('End live session');box.setText('Save your files on another drive before leaving.')
        reboot=box.addButton('Restart',QMessageBox.ButtonRole.AcceptRole)
        off=box.addButton('Power off',QMessageBox.ButtonRole.DestructiveRole)
        box.setDefaultButton(box.addButton(QMessageBox.StandardButton.Cancel))
        box.exec()
        if box.clickedButton() in [reboot,off]:self.external('systemctl','reboot' if box.clickedButton()==reboot else 'poweroff')
    def closeEvent(self,event):
        event.ignore();self.back()

app=QApplication(['aridconsole']); app.setDesktopFileName('aridconsole');app.setStyle('Fusion')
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
window.showMaximized();window.setFocus()
app.exec()
