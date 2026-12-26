"""Desktop preview. Only the shared presentation layer is imported."""
import hashlib
import json
import sys
import time
from pathlib import Path as LocalPath
if not getattr(sys,'frozen',False):
    sys.path.insert(0,str(LocalPath(__file__).resolve().parents[1]/'live'))

from PyQt6.QtCore import Qt, QTimer, pyqtSignal
from PyQt6.QtWidgets import QComboBox, QPlainTextEdit
from workspace import Workspace,application,label
from accountview import AccountMenu
from instruments import Key,leaf,mint,cream
from checkview import CheckView,VerifyView,Result
from statusviews import HardwareView
from ntfs_ui import Sheet,FollowupSheet,accept_risk,toggle
from results import AccountTiles,account_tiles,audit_rows,comparison,report
from session import Session,Path,DRIVES,ROOT
from browser import Browser


class Relay(Key):
    changed=pyqtSignal()
    details={'off':'DISABLED','authorized':'KEY AUTHORIZED   /   relay'}

    def __init__(self):
        super().__init__('SSH ON  /  DISABLE',self.stop,'close',primary=True,mini=True)
        self.setFixedWidth(193)
        self.state='off'
        self.hide()

    def refresh(self):
        self.setVisible(self.state!='off')

    def switch(self,state):
        self.state=state
        self.refresh()
        self.changed.emit()

    def stop(self):
        self.switch('off')


def confirm(parent,title,text,action='CONTINUE',icon='verify'):
    box=Sheet(parent,title)
    box.text(text)
    box.actions(action,icon)
    result=box.exec()
    box.deleteLater()
    return bool(result)


def picker(parent,title,items,action,selected=''):
    box=Sheet(parent,title)
    choice=QComboBox()
    choice.addItems(items)
    choice.setCurrentText(selected)
    box.box.addWidget(choice)
    box.actions(action,'open')
    choice.setFocus()
    result=choice.currentText() if box.exec() else None
    box.deleteLater()
    return result


class Preview(Workspace):
    def __init__(self):
        from journal import Journal
        self.journal=Journal()
        self.session=Session()
        self.started=time.monotonic()
        self.windowsOpen=[]
        super().__init__()
        self.setWindowTitle('Aridlin Recovery  /  UI Preview')
        self.brandName.setText('ARIDLIN   /   PREVIEW')
        self.brandName.setToolTip('Changes stay in this session. Nothing is written to your devices.')
        self.setMinimumSize(720,520)
        size=self.screen().availableGeometry()
        self.resize(min(1280,size.width()-60),min(800,size.height()-90))
        self.progress=QTimer(self)
        self.progress.setInterval(30)
        self.progress.timeout.connect(self.advance)

    def extras(self):return []
    def hasRecovery(self):return True
    def createRelay(self):return Relay()

    def updateStats(self):
        t=int(time.monotonic()-self.started)+742
        used=3.1+(t//4%5)*.1
        self.ram.set(used/16)
        self.amount.setText(f'{used:.1f} / 16.0 GiB')
        self.mode.setText('UEFI   /   HYPRLAND')
        self.clock.setText(time.strftime('%H:%M'))
        self.uptime.setText(f'UP  {t//3600:02d}:{t//60%60:02d}')
        self.hud.setText('LINK UP' if self.session.wifi or self.session.ethernet else 'OFFLINE')

    def showResult(self,text,view):
        self.notify(text)
        self.present(view)

    def animate(self,title,finished):
        if self.busy:return
        self.busyState(True)
        self.notify(title)
        self.present(report([(title,'',leaf)]))
        self.details.hide()
        self.bar.set(0)
        self.step=0
        self.finished=finished
        self.progress.start()

    def advance(self):
        self.step+=1
        self.bar.set(self.step/25)
        if self.step==25:
            self.progress.stop()
            self.busyState(False)
            self.bar.set(1)
            done,self.finished=self.finished,None
            done()

    def rescan(self):
        self.vol.clear()
        for d in DRIVES:
            if (self.vol.property('accountsOnly') or self.vol.property('ntfsOnly') or self.vol.property('appsOnly')) and d['fstype']!='ntfs':continue
            self.vol.addItem('    '.join([d['path'],d['label'],d['fstype'].upper(),d['size']]),dict(d,mountpoints=[]))

    def reviewApps(self,chosen):
        from appview import confirm
        from session import VOLUMES
        item=self.accountVolume()
        if not item or not chosen:return
        if item['dirty']:return self.notify('Volume is dirty. Check it in Windows first.')
        name=item['label']
        folder=ROOT/name/'Aridlin Apps'
        if any(folder/app.name in self.session.nodes for app in chosen):
            return self.notify('An app folder already exists. Existing files are never replaced.')
        sizes={app.name:app.size+65536 for app in chosen}
        plan=dict(sizes=sizes,required=sum(sizes.values()),free=VOLUMES[name][3]*2**30)
        if not confirm(self,item,chosen,plan,preview=True):return
        results=[]
        def copy(index):
            app=chosen[index]
            def completed():
                path=folder/app.name/app.exe
                self.session.put(path,'Preview only   /   '+app.name+' '+app.version)
                results.append(f'{app.name}   /   Simulated portable copy   /   {path}')
                if index+1<len(chosen):copy(index+1)
                else:
                    self.journal.add('apps-copy')
                    self.notify('\n'.join(results))
            self.animate(f'{index+1}/{len(chosen)}   /   Copying '+app.name,completed)
        copy(0)

    def accountHint(self):
        super().accountHint()
        if self.vol.currentData():self.listAccounts(focus=False)

    def inspect(self):
        volume=self.vol.currentData()
        names=[]
        if self.latest.isChecked():names.append('NEXT.txt')
        if self.archive.isChecked():names.append(time.strftime('Check-%Y%m%d-%H%M%S.txt'))
        def done():
            command={'ntfs':'ntfsfix -n','ext4':'e2fsck -fn','exfat':'fsck.exfat -n'}[volume['fstype']]
            text='Read only   /   '+command+' '+volume['path']+'\n'
            if volume.get('dirty'):
                text+='NTFS dirty flag set. Run CHKDSK in Windows.\nReview results before any repair. Exit code 1.\n'
            else:text+='Metadata and allocation tables checked.\nNo errors reported by this check.\n'
            text+=('Saved   /   ARIDLOG   /   '+', '.join(names) if names else 'Session only. No USB report requested.')
            for name in names:self.session.put(ROOT/'ARIDLOG'/name,text)
            self.journal.add('check','Review' if volume.get('dirty') else 'Completed')
            self.session.record('Drive check',volume['label'])
            self.showResult(text,CheckView(text))
        self.animate('CHECKING   /   '+volume['label'],done)

    def prepareWindows(self):
        volume=self.vol.currentData()
        box=FollowupSheet(self,volume)
        ok=box.exec()
        choices=box.choices()
        box.deleteLater()
        if not ok:return
        text=volume['label']+'   /   '+volume['uuid']+'\n'+'\n'.join(k.upper() for k,v in choices.items() if v)
        self.session.put('/ARIDLOG/Prepare-NTFS.bat',text)
        self.instructions('ARIDLOG   /   Prepare-NTFS.bat\n'+text)

    def reviewBoot(self):
        volume=self.vol.currentData()
        path=ROOT/volume['label']/self.bootFile.currentText()
        old=self.session.nodes.get(path)
        if old is None:return self.instructions('MISSING FILE\n'+str(path))
        digest=hashlib.sha256(old.encode()).hexdigest()
        self.instructions('ORIGINAL FILE\n'+str(path)+'\n\nSHA-256\n'+digest)
        if not confirm(self,'Replace boot file',f'{path}\nSource    Archive / Reference / {path.name}\nBackup    {path.name}.bak','REVIEW REPAIR'):return
        if volume['dirty'] and not accept_risk(self,'Unclean NTFS volume','Pending changes may be lost.','ALLOW RECOVERY'):return
        backup=path.with_name(path.name+'.bak')
        if backup in self.session.nodes:return self.instructions('BACKUP ALREADY EXISTS\n'+str(backup))
        if not confirm(self,'Confirm replacement','Keep the original file beside the replacement?','REPLACE'):return
        self.session.put(backup,old)
        self.session.put(path,'Restored from Archive / Reference / '+path.name)
        self.journal.add('ntfs-repair')
        self.session.record('Replace file',volume['label'])
        self.animate('VERIFYING   /   '+path.name,lambda:self.instructions('VERIFIED\n'+str(path)+'\n\nBACKUP\n'+str(backup)))

    def listAccounts(self,select=None,focus=True):
        d=self.vol.currentData()
        if not d:return
        users=self.session.accounts[d['label']]
        text='LOCAL ACCOUNTS  /  '+d['path']+'\n'
        for rid,name,state,admin in users:
            text+=f'{rid}   {name}   /   {state}'+('   /   Administrators' if admin else '')+'\n'
        text+=f'{len(users)} local accounts, {sum(u[3] for u in users)} in Administrators.'
        self.showResult(text,account_tiles(text,self.changeAccount))
        cards=self.display.currentWidget().findChild(AccountTiles)
        if select is not None:cards.setCurrentRow(select)
        if focus:cards.setFocus()
        self.session.record('List accounts',d['label'])

    def changeAccount(self,selected=None):
        d=self.vol.currentData()
        cards=self.display.currentWidget().findChild(AccountTiles)
        user=cards.selected_user() if cards else None
        if selected and selected!=user:return
        if not user:return self.listAccounts(0)
        actions=['Enable account','Disable account','Add to Administrators','Remove from Administrators']
        box=AccountMenu(self,actions,self.vol.currentText(),user)
        action=box.exec()
        box.deleteLater()
        if not action:return
        vol=d['label']
        rows=self.session.accounts[vol]
        index=rows.index(user)
        rid,name,state,admin=user
        if not confirm(self,actions[action-1],f'{name}    /    {vol}\nArchive / Backups   ·   SAM + SAM.LOG1 + rollback records.\n1.2 MiB estimated   /   1,254 GiB free. No disk image.','BACK UP & APPLY'):return
        snapshots=self.session.backups[vol]
        key=f'{vol}-{len(snapshots)+1:02d}'
        snapshots.append((key,rows.copy()))
        self.session.put('/Archive/Backups/'+key+'/manifest.txt',vol+'\n'+actions[action-1]+'\n'+name)
        if action<=2:state=('enabled' if action==1 else 'disabled')+state[len(state.split(';')[0]):]
        else:admin=action==3
        rows[index]=(rid,name,state,admin)
        self.journal.add('accounts-change')
        self.session.record(actions[action-1],vol)
        self.listAccounts(index)

    def rollbackAccount(self):
        vol=self.vol.currentData()['label']
        history=self.session.backups[vol]
        if not history:return self.instructions('NO CHANGES YET\nA backup is created when you change an account on '+vol+'.')
        key,rows=history[-1]
        if not confirm(self,'Roll back',f'Restore {vol} from Archive / Backups / {key}?','RESTORE','history'):return
        self.session.accounts[vol]=rows
        history.pop()
        self.journal.add('accounts-rollback')
        self.session.record('Rollback',vol)
        self.listAccounts()

    def accountAudit(self):
        text='\n'.join(json.dumps(row) for row in self.session.audit)
        self.showResult(text,audit_rows(text))

    def compareAccessibility(self):
        text='ACCESSIBILITY FILE COMPARISON  /  '+self.vol.currentData()['label']+'\n'
        text+='\n'.join(name+'   /   matches reference' for name in ['Magnify.exe','Narrator.exe','osk.exe','sethc.exe','Utilman.exe'])
        self.animate('COMPARING   /   Archive · System32',lambda:self.showResult(text,comparison(text)))

    def diagnose(self):
        from samples import system
        from healthview import show_scan
        data=system()
        data['links']={'enp4s0':'up' if self.session.ethernet else 'down',
                       'wlan0':'up' if self.session.wifi else 'down'}
        self.scanExport.setEnabled(False)
        self.animate('READING SENSORS',lambda:show_scan(self,data))

    def memoryTest(self):
        from memorytest import run
        run(self,13212057,simulate=True)

    def exportHealth(self):
        self.saveReport('Diagnosis',self.lastScan.report(),self.scanStamp)

    def saveReport(self,prefix,text,stamp):
        name=time.strftime(prefix+'-%Y%m%d-%H%M%S.txt')
        self.session.put(ROOT/'ARIDLOG'/name,text)
        self.session.record(prefix,'ARIDLOG')
        stamp.setText('SAVED   /   ARIDLOG   /   '+name)

    def inventory(self):
        pci='01:00.0 VGA controller: Radeon RX 7800 XT\n02:00.0 Network controller: Intel Wi-Fi 6E AX210\n03:00.0 Ethernet controller: Realtek 2.5GbE'
        usb='Bus 001 Device 002: ID 0781:5583 Ultra Fit\nBus 002 Device 001: ID 046d:c548 USB Receiver'
        disks=json.dumps(dict(blockdevices=[dict(name=d['path'][5:],model=d['label'],size=d['size'],tran=bus)
                                          for d,bus in zip(DRIVES,['nvme','usb','sata','sd'])]))
        view=HardwareView()
        view.load('6.18.6-arch1-1',pci,disks,usb)
        self.showResult('\n'.join([pci,disks,usb]),view)

    def driveHealth(self):
        view=Result('Drive health',True,[('NVME','Windows   /   34 °C   /   99% remaining'),
                     ('USB','Studio   /   37 °C   /   No media errors'),('SATA','Archive   /   32 °C   /   0 pending sectors')])
        self.showResult('SMART   /   PASSED\nPower-on hours    2,841\nData written    18.6 TB',view)

    def verify(self):
        text='System image verified   /   982 MiB\nSHA-256   '+hashlib.sha256(b'arid.sfs').hexdigest()
        self.animate('VERIFYING LIVE IMAGE',lambda:self.showResult(text,VerifyView(text)))

    def networkStatus(self):
        s=self.session
        wired='connected:Wired' if s.ethernet else 'disconnected:'
        radio='connected:'+s.wifi if s.wifi else 'disconnected:'
        devices=f'enp4s0:ethernet:{wired}\nwlan0:wifi:{radio}'
        ips=('enp4s0 UP 192.0.2.24/24\n' if s.ethernet else '')+('wlan0 UP 192.0.2.45/24' if s.wifi else '')
        self.networkData=devices,ips
        self.showNetwork()
        self.updateStats()

    def wifi(self):
        name=picker(self,'Wi-Fi',['Studio 5G','Workshop','Guest','Disconnect'],'APPLY',self.session.wifi)
        if name:
            self.session.wifi='' if name=='Disconnect' else name
            self.networkStatus()

    def connections(self):
        box=Sheet(self,'Connections')
        wired=toggle('Ethernet   /   enp4s0',self.session.ethernet)
        wifi=toggle('Wi-Fi   /   wlan0',bool(self.session.wifi))
        box.box.addWidget(wired)
        box.box.addWidget(wifi)
        box.actions('APPLY','verify')
        if box.exec():
            self.session.ethernet=wired.isChecked()
            self.session.wifi=(self.session.wifi or 'Studio 5G') if wifi.isChecked() else ''
            self.networkStatus()
        box.deleteLater()

    def ssh(self):
        if confirm(self,'Live Linux SSH','Workshop laptop   /   ED25519\nAllow relay access until disabled or restarted?','START SSH','net'):
            self.relay.switch('authorized')

    def document(self,parent,title,text):
        box=Sheet(parent,title)
        area=QPlainTextEdit(text)
        area.setReadOnly(True)
        area.setTabChangesFocus(True)
        box.box.addWidget(area)
        box.box.addWidget(Key('BACK',box.reject,'back'))
        box.exec()
        box.deleteLater()

    def bootScan(self):
        from bootview import show
        findings=[]
        for name in ('Windows','Studio'):
            findings.append(dict(group='Boot',state='INFO',title=name,detail='Windows installation'))
            for file in ('winload.efi','winload.exe','ntoskrnl.exe'):
                path=ROOT/name/'Windows/System32'/file
                present=bool(self.session.nodes.get(path))
                findings.append(dict(group='Boot',state='INFO' if present else 'REVIEW',
                                     title=str(path),detail='Present' if present else 'Missing file'))
        for title,detail in [('EFI / Boot manager','Expected file header present'),
                             ('EFI / BCD','Expected registry header present'),
                             ('Boot0001','Windows Boot Manager'),('Boot0002','USB')]:
            findings.append(dict(group='Boot',state='INFO',title=title,detail=detail))
        self.animate('CHECKING BOOT FILES',lambda:show(self,findings))

    def partitionMap(self):
        from topology import show
        from samples import system
        show(self,system()['disks'])

    def rescueList(self):
        from samples import rescue_devices
        from rescueview import devices
        devices(self,rescue_devices())

    def runRescue(self,request):
        from imaging import start
        start(self,request)

    def pauseRescue(self):
        self.stopImage()

    def diskImages(self,parent=None):
        parent=parent or self
        name=picker(parent,'Disk images',[d['label']+'    /    '+d['size'] for d in DRIVES],'CREATE IMAGE')
        if name:
            src=name.split()[0]
            dest='/Archive/Images/' if src!='Archive' else '/Studio/Images/'
            target=dest+src+'-'+time.strftime('%H%M%S')+'.img'
            self.session.put(target,'Image of '+name)
            self.session.record('Image created',src)
            if parent is self:self.animate('CREATING IMAGE',lambda:self.instructions('IMAGE VERIFIED\n'+target))
            else:
                parent.refresh()
                parent.status.setText('IMAGE CREATED    /    '+target)

    def partitionEditor(self):
        name=picker(self,'Partitions',[d['path']+'    /    '+d['label'] for d in DRIVES],'INSPECT')
        if name:
            d=next(x for x in DRIVES if x['path']==name.split()[0])
            self.instructions('PARTITION MAP\n'+name+'\n\nFILESYSTEM\n'+d['fstype'].upper()+'    /    '+d['size']+'\n\nALIGNMENT\n1 MiB    /    GPT')

    def openFiles(self,start='/Windows',readonly=False):
        browser=Browser(self,start,readonly)
        browser.setParent(self,Qt.WindowType.Window)
        browser.setAttribute(Qt.WidgetAttribute.WA_DeleteOnClose)
        browser.setWindowModality(Qt.WindowModality.WindowModal)
        browser.resize(self.size())
        self.windowsOpen.append(browser)
        browser.destroyed.connect(lambda:self.windowsOpen.remove(browser))
        browser.show()
        browser.active.tree.setFocus()
        return browser

    def browse(self):self.openFiles('/'+self.vol.currentData()['label'],True)
    def partition(self,n,expected):self.openFiles('/'+expected)

    def terminal(self,parent=None,cwd=ROOT,locked=None):
        from shell import Terminal
        box=Terminal(parent or self,self.session,cwd,locked)
        box.exec()
        box.deleteLater()

    def endSession(self,action):
        if action=='poweroff':return self.close()
        if action=='recovery':
            choice=picker(self,'Windows Recovery',['Startup Repair','Command Prompt','System Restore','Uninstall Updates'],'OPEN')
            if not choice:return
            if choice=='Command Prompt':return self.terminal(cwd=ROOT/'ARIDTOOLS')
            text={'Startup Repair':'Windows   /   Boot files intact. No repairs required.',
                  'System Restore':'Restore points\n09:15    Before display driver update\n08:40    Before application install',
                  'Uninstall Updates':'Quality update    /    KB5062553\nFeature update    /    Windows 11 24H2'}[choice]
            return self.document(self,choice,text)
        from journal import Journal
        self.journal=Journal()
        self.session=Session()
        self.lastScan=None
        self.relay.stop()
        self.parentPage=None
        self.back()
        self.updateStats()


if __name__=='__main__':
    app=application()
    window=Preview()
    window.show()
    window.setFocus()
    sys.exit(app.exec())
