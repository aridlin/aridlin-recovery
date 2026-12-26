#!/usr/bin/python
import sys, os, time, subprocess as sp, json, hashlib
from pathlib import Path
from PyQt6.QtWidgets import QApplication,QMessageBox,QFileDialog,QInputDialog,QLineEdit
from PyQt6.QtGui import QShortcut,QKeySequence
from PyQt6.QtCore import QProcess,QThread,pyqtSignal
from instruments import *
from workspace import Workspace,application
from authorization import AuthorizationDialog
from accountview import AccountMenu
from results import AccountTiles, account_tiles, audit_rows, comparison, report
from relay import RelaySwitch
import fields
import recovery_boot
import displays
base=Path(__file__).parent
runtime=Path('/run/arid')
media=runtime/'disc'
helper='/usr/local/bin/arid-helper'
def output(*args):
    try:return sp.check_output(args,stderr=sp.DEVNULL,text=True,timeout=4).strip()
    except (OSError,sp.SubprocessError):return ''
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

class Console(Workspace):
    def __init__(self):
        from journal import Journal
        self.journal=Journal.live()
        self.listPermissions=set()
        self.layoutConfig=displays.restore()
        super().__init__()

    def displaySettings(self):
        if self.busy or self.deck.currentIndex():return
        self.origin=self.displayButton
        self.parentPage=None
        displays.page(self)
        self.focusPage()

    def createRelay(self):
        return RelaySwitch(self,helper)

    def hasRecovery(self):
        return recovery_boot.available(runtime)

    def endSession(self,action):
        if action=='recovery':
            self.external('pkexec',helper,'restart-recovery')
        elif action in ('reboot','poweroff'):
            self.external('systemctl',action)

    def openFiles(self):
        self.external(sys.executable,str(base/'files.py'))

    def bootScan(self):
        from bootview import show
        self.task(['pkexec',helper,'boot-check'],'Checking Windows boot files',
                  lambda text:show(self,json.loads(text)))

    def partitionMap(self):
        from topology import show
        if (runtime/'device').is_file():
            self.task(['pkexec',helper,'partition-map'],'Reading partition layout',
                      lambda text:show(self,json.loads(text)))
        else:
            from probes import topology as disks
            show(self,disks())

    def rescueList(self):
        import rescueview
        self.rescueStart.setEnabled(False)
        self.rescueResume.setEnabled(False)
        self.task(['pkexec',helper,'rescue-list'],'Checking disk availability',
                  lambda text:rescueview.devices(self,json.loads(text)))

    def runRescue(self,request):
        from rescuejob import start
        start(self,helper,request)

    def pauseRescue(self):
        if self.imager:self.imager.closeWriteChannel()

    def diskImages(self):
        self.external('gnome-disks')

    def driveHealth(self):
        self.external('/usr/local/bin/arid-smart')

    def connections(self):
        self.external('nm-connection-editor')

    def extras(self):
        extras=[]
        for path, key, button in [
            ('Rookfall/rookfall', 'R', ('ROOKFALL', self.rook, 'rook')),
            ('Kalwer/kalwer', 'K', ('KALWER', self.kalwer, 'kalwer')),
        ]:
            if os.access(media/path, os.X_OK):
                extras.append(button)
                QShortcut(QKeySequence(key), self, activated=lambda f=button[1]: self.hot(f))
        return extras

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
    def task(self,cmd,title,callback=None,data=None):
        if self.busy:return
        self.busyState(True);self.notify(title)
        p=QProcess(self);self.proc=p;p.setProcessChannelMode(QProcess.ProcessChannelMode.MergedChannels)
        action=cmd[2] if len(cmd)>2 and cmd[1]==helper else ''
        renderer={'accounts-list':lambda text:account_tiles(text,self.changeAccount), 'accounts-audit':audit_rows,
                  'accounts-verify':comparison}.get(cmd[2]) if len(cmd)>2 and cmd[1]==helper else None
        check=len(cmd)>2 and cmd[1:3]==[helper,'check']
        self.buf=bytearray()
        def output_ready():
            self.buf.extend(bytes(p.readAllStandardOutput()))
            if renderer or check or cmd[-1].endswith('probes.py') or (len(cmd)>2 and cmd[2] in ('ntfs-status','ntfs-inspect','diagnose','rescue-list','boot-check','partition-map')):return
            self.notify(title+'\n\n'+self.buf.decode(errors='replace'))
            self.readout.verticalScrollBar().setValue(self.readout.verticalScrollBar().maximum())
        def done(code,status):
            output_ready()
            p.deleteLater()
            self.busyState(False)
            text=self.buf.decode(errors='replace').strip()
            self.notify(title+'\n\n'+text)
            ok=code==0 and status==QProcess.ExitStatus.NormalExit
            if action not in ('boot-check','diagnose') or not ok:
                self.journal.add(action,'Completed' if ok else 'Review' if check else 'Failed')
            if check and status==QProcess.ExitStatus.NormalExit and text.startswith('Read only   /   '):
                from checkview import CheckView
                self.present(CheckView(text))
            if ok:
                self.bar.set(1)
                if renderer:
                    self.present(renderer(text))
                    cards=self.display.currentWidget().findChild(AccountTiles)
                    if cards:cards.setFocus()
                if callback:
                    try:callback(text)
                    except (ValueError,TypeError,KeyError):
                        self.journal.add(action,'Failed')
                        self.notify('Invalid response. Rescan to retry.')
            else:self.readout.appendPlainText('Review the result above. Exit code '+str(code))
        def error(err):
            if err==QProcess.ProcessError.FailedToStart:
                self.journal.add(action,'Failed')
                self.busyState(False);self.notify(p.errorString());p.deleteLater()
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
    def rescan(self):
        apps=self.vol.property('appsOnly')
        accounts=self.vol.property('accountsOnly')
        ntfs=self.vol.property('ntfsOnly')
        self.vol.clear()
        if not (runtime/'device').is_file():return self.notify('Boot the recovery USB to inspect drives.')
        boot=(runtime/'device').read_text().strip()
        items=json.loads(output('lsblk','-Jlp','-o','PATH,TYPE,FSTYPE,LABEL,SIZE,PKNAME,MOUNTPOINTS,UUID,PARTUUID,DISK-SEQ') or '{}')
        for d in items.get('blockdevices',[]):
            if d['path']==boot or d['pkname']==boot or d['type'] not in ['disk','part','crypt','lvm']:continue
            if (accounts or ntfs or apps) and (d['fstype']!='ntfs' or any(d['mountpoints'])):continue
            if d['fstype'] not in ('ntfs','ext2','ext3','ext4','vfat','exfat','btrfs','xfs'):continue
            self.vol.addItem('    '.join([d['path'],d['label'] or 'Untitled',d['fstype'].upper(),d['size']])+('   MOUNTED' if any(d['mountpoints']) else ''),d)
        if apps:return
        if ntfs:return self.ntfsHint()
        if accounts:
            return self.accountHint()
        self.explain()
    def reviewApps(self,chosen):
        from appview import confirm
        item=self.accountVolume()
        if not item or not chosen:return
        request=dict(uuid=item['uuid'],apps=[app.name for app in chosen])
        def reviewed(text):
            try:plan=json.loads(text.splitlines()[-1])
            except (ValueError,IndexError):return self.notify('Could not read the app review.')
            self.notify('USB packages verified. Review the selected portable copies.')
            if confirm(self,item,chosen,plan):
                request['required']=plan['required']
                self.task(['pkexec',helper,'apps-copy',item['path']],'Portable copies',data=json.dumps(request).encode())
        self.task(['pkexec',helper,'apps-review',item['path']],'Checking packages and Windows volume',
                  reviewed,json.dumps(request).encode())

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
        from ntfs_ui import accept_risk
        from sourcesheet import SourceSheet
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
    def partitionEditor(self):
        boot=(runtime/"device").read_text().strip()
        disks=[s.split()[0] for s in output("lsblk","-dnpo","PATH,TYPE").splitlines() if s.endswith("disk") and s.split()[0]!=boot]
        if disks:self.external("gparted",*disks)
        else:self.notify("No other disks found. The boot disk is excluded.")
    def diagnose(self):
        from healthview import show_scan
        if self.busy:return
        self.scanExport.setEnabled(False)
        def finish(text):
            show_scan(self,json.loads(text))
        cmd=['pkexec',helper,'diagnose'] if (runtime/'device').is_file() else [sys.executable,str(base/'probes.py')]
        self.task(cmd,'Reading sensors and drive health',finish)

    def memoryTest(self):
        from memorytest import run
        from probes import read
        free=next((int(s.split()[1]) for s in read(Path('/proc/meminfo')).splitlines()
                   if s.startswith('MemAvailable:')),0)
        run(self,free)

    def exportHealth(self):
        self.saveReport('Diagnosis',self.lastScan.report(),self.scanStamp)

    def saveReport(self,name,text,stamp):
        folder=QFileDialog.getExistingDirectory(self,'Save report','/run/media/live')
        if not folder:return
        path=Path(folder)/time.strftime(name+'-%Y%m%d-%H%M%S.txt')
        try:
            content=text.encode()
            with path.open('xb') as f:
                f.write(content)
                f.flush()
                os.fsync(f.fileno())
            if path.read_bytes()!=content:
                raise OSError('Report verification failed.')
        except OSError as e:
            return QMessageBox.warning(self,'Save report',str(e))
        stamp.setText('SAVED   /   '+path.name)
        stamp.setToolTip(str(path))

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
            self.journal.add('verify','Completed' if t.startswith('System image verified') else 'Failed')
            if t.startswith('System image verified'):self.bar.set(1)
            from checkview import VerifyView
            self.present(VerifyView(t))
        self.thread.percent.connect(step);self.thread.result.connect(end);self.thread.start()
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
        def measure(folder=''):
            self.task(['pkexec',helper,'accounts-space',item['path']],'Checking rollback space',review,
                      json.dumps({'backup':folder}).encode())
        def review(text):
            try:plan=json.loads(text.splitlines()[-1])
            except (ValueError,IndexError):return self.notify('Could not read the backup estimate.')
            if plan['uuid']!=item.get('uuid'):return self.notify('Volume changed. Rescan and review again.')
            files=', '.join(plan['files'])
            size=sum(plan['files'].values())
            summary=f'{files} ({size:,} bytes) plus rollback records. No disk image.'
            if 'parent' not in plan:
                folder=QFileDialog.getExistingDirectory(self,
                    f'{summary} Choose separate private Linux storage (ext4, XFS or Btrfs).','/run/media/live')
                if folder:measure(folder)
                return
            detail=(f'{choice} for {name} (RID {rid:08X}) on {item["path"]}. {summary}\n'
                    f'{plan["parent"]}  /  {plan["required"]:,} bytes estimated including allocation and metadata, '
                    f'{plan["free"]:,} bytes available.\n'
                    'Keep this sensitive backup private. Fully shut down Windows with hibernation disabled. '
                    'Group changes affect access and permissions.')
            if plan['free']<plan['required']:
                return self.notify('Insufficient backup space. Choose a different drive.\n'+detail)
            if AuthorizationDialog(self,detail).exec():
                data=json.dumps(dict(operation=choices[choice],rid=rid,name=name,backup=plan['parent'],plan=plan)).encode()
                self.task(['pkexec',helper,'accounts-change',item['path']],'Changing account',data=data)
        measure()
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
        # A reattached disk may reuse its /dev name. Scope consent to this
        # volume on this disk attachment and never reuse it for a write.
        identity=tuple(item.get(key) for key in ('path','uuid','partuuid','disk-seq'))
        if identity not in self.listPermissions:
            dialog=AuthorizationDialog(self,'List local account names on '+item['path']+' read only. Approval lasts for this volume in the current live session.')
            if not dialog.exec():return
            self.listPermissions.add(identity)
        self.task(['pkexec',helper,'accounts-list',item['path']],'Reading local accounts')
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
    def networkStatus(self,notice=''):
        self.networkData=None
        self.relay.refresh()
        self.networkData=(output('nmcli','-t','--escape','yes','-f','DEVICE,TYPE,STATE,CONNECTION','device','status'),
                          output('ip','-br','address'))
        self.showNetwork(notice)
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
    def closeEvent(self,event):
        event.ignore();self.back()

app=application()
window=Console()
if os.environ.get('XDG_SESSION_TYPE')=='x11': window.setWindowFlag(Qt.WindowType.FramelessWindowHint)
if QApplication.platformName().startswith('wayland'):window.show()
else:window.showMaximized()
if window.layoutConfig:
    def place():
        try:
            if displays.prefs.compatible(window.layoutConfig,displays.prefs.detect(displays.WAYLAND)):
                displays.move_console(window,window.layoutConfig)
        except displays.ERRORS:pass
    QTimer.singleShot(500,place)
window.setFocus()
app.exec()
