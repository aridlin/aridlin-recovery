"""Portable, windowed Aridlin diagnostics for the current host."""
import json
import os
from pathlib import Path
import re
import sys
import time

HERE=Path(__file__).resolve().parent
sys.path[:0]=[str(HERE),str(HERE.parent/'live')]
from PyQt6.QtCore import QThread, pyqtSignal
from PyQt6.QtWidgets import QComboBox, QFileDialog, QLineEdit

import backend
from titlebar import TitleBar
import healthview
import topology
from diagnosis import Finding, drive, size
from instruments import Key
from journal import Journal
from workspace import Workspace, application, note, row


class Job(QThread):
    progress=pyqtSignal(float)
    def __init__(self,parent,work):
        super().__init__(parent)
        self.work=work
        self.error=''

    def run(self):
        try:
            self.result=self.work(self.progress.emit)
        except Exception as e:
            self.error=str(e) or type(e).__name__


class Desktop(Workspace):
    desktop=True

    def __init__(self):
        self.journal=Journal()
        self.lastScan=None
        super().__init__()
        self.setWindowTitle('Aridlin Recovery  /  Desktop')
        self.setFocus()
        self.titleBar=TitleBar(self)
        area=self.screen().availableGeometry()
        self.resize(min(1140,area.width()),min(760,area.height()))
        self.setMinimumSize(720,520)

    def homeActions(self):
        return [('Drive check',self.disks,'disk'),
                ('System diagnosis',lambda:healthview.diagnosis_page(self),'chip'),
                ('Partition map',lambda:topology.page(self),'folder'),
                ('Network adapters',self.network,'net'),
                ('File checksum',self.verify,'file')]

    def extras(self):
        return []

    def updateStats(self):
        self.clock.setText(time.strftime('%H:%M'))
        self.mode.setText('WINDOWS' if backend.WINDOWS else 'LINUX')
        self.hud.setText('DESKTOP')
        try:
            total,free,uptime=backend.stats()
            self.amount.setText(f'{(total-free)/2**30:.1f} / {total/2**30:.1f} GiB')
            self.ram.set(1-free/total)
            self.uptime.setText(f'UP  {uptime//3600:02d}:{uptime//60%60:02d}')
        except (OSError,ValueError,KeyError,IndexError,ZeroDivisionError):
            self.amount.setText('Unavailable')

    def task(self,title,work,success,action=None):
        if self.busy:return
        self.busyState(True)
        self.notify(title)
        job=Job(self,work)
        job.progress.connect(self.bar.set)
        def finish():
            self.busyState(False)
            try:
                if job.error:raise ValueError(job.error)
                success(job.result)
            except (ValueError,KeyError,OSError,TypeError) as e:
                if action:self.journal.add(action,'Failed')
                self.instructions('CHECK INCOMPLETE\n'+str(e))
            finally:
                job.deleteLater()
        job.finished.connect(finish)
        self.job=job
        job.start()

    def closeEvent(self,event):
        if self.busy:
            event.ignore()
            self.hud.setText('CHECK RUNNING')
        else:super().closeEvent(event)

    def saveReport(self,name,text,stamp):
        dest,_=QFileDialog.getSaveFileName(self,'Save report',name+time.strftime('-%Y%m%d-%H%M%S.txt'),'Text (*.txt)')
        if not dest:return
        try:
            payload=text.encode('utf-8')
            with open(dest,'xb') as f:f.write(payload)
            if Path(dest).read_bytes()!=payload:raise OSError('Report verification failed.')
            stamp.setText('Saved and verified   /   '+Path(dest).name)
        except FileExistsError:stamp.setText('Choose a new file name. Existing reports are preserved.')
        except OSError as e:stamp.setText(str(e))

    def diagnose(self):
        self.scanExport.setEnabled(False)
        self.task('Reading hardware and storage…',lambda _:backend.inventory(),
                  lambda data:healthview.show_scan(self,data),'diagnose')

    def exportHealth(self):
        self.saveReport('Diagnosis',self.lastScan.report(),self.scanStamp)

    def partitionMap(self):
        self.diskPicker.clear()
        self.task('Reading disk layout…',lambda _:backend.inventory()['disks'],lambda disks:topology.show(self,disks))

    def cards(self,items,details):
        self.notify(details)
        view=healthview.Cards()
        view.populate(items)
        self.present(view)

    def network(self):
        box=self.page('Network adapters')
        def show(links):
            self.journal.add('network','Completed' if links else 'Incomplete')
            if not links:return self.notify('No network adapters reported.')
            self.cards([Finding('Network',name,'Link   /   '+(value or 'unknown')) for name,value in links.items()],
                       json.dumps(links,indent=2,ensure_ascii=False))
        def scan():
            self.task('Reading network interfaces…',lambda _:backend.inventory()['links'],show,'network')
        box.addWidget(Key('RESCAN',scan,'reload',mini=True))
        scan()

    def disks(self):
        box=self.page('Drive check')
        select=row()
        picker=QComboBox()
        picker.setAccessibleName('Drive or partition')
        picker.setSizeAdjustPolicy(picker.SizeAdjustPolicy.AdjustToMinimumContentsLengthWithIcon)
        select.addWidget(picker,1)
        select.addWidget(Key('RESCAN',lambda:scan(),'reload',mini=True))
        box.addLayout(select)
        actions=row()
        check=Key('CHECK FILESYSTEM',lambda:runCheck(),'disk',mini=True)
        actions.addWidget(check)
        smart=Key('READ SMART',lambda:readSmart(),'chip',mini=True)
        if not backend.WINDOWS:actions.addWidget(smart)
        save=Key('SAVE REPORT',lambda:self.saveReport('Drive',self.readout.toPlainText(),stamp),'file',mini=True)
        actions.addWidget(save)
        box.addLayout(actions)
        stamp=note(box,'')
        def present():
            check.setEnabled(False)
            smart.setEnabled(False)
            save.setEnabled(False)
            if not picker.currentData():return self.notify('No physical disks reported.')
            disk,part=picker.currentData()
            items=[drive(disk),Finding('Storage',part['name'],topology.describe(part))]
            if part.get('free') is not None:
                items.append(Finding('Storage','Available space',size(part['free'])))
            try:
                backend.filesystem_command(part)
                check.setEnabled(True)
                stamp.setText('Read only. Image a failing disk before checking. Active volumes may report transient errors.')
            except ValueError as e:stamp.setText(str(e))
            smart.setEnabled(bool(re.fullmatch(r'(sd[a-z]+|nvme\d+n\d+|hd[a-z]+)',disk['name'])))
            save.setEnabled(True)
            report='\n'.join(f'{item.state}   /   {item.title}\n{item.detail}' for item in items)
            self.cards(items,report)
        picker.currentIndexChanged.connect(lambda _:present())
        def loaded(data):
            for disk,part in backend.selections(data):
                picker.addItem('    /    '.join(filter(None,[disk['name'],disk.get('model') if part is disk else part['name'],
                                                           part.get('fstype'),size(part['size'])])),(disk,part))
            present()
        def scan():
            picker.clear()
            present()
            self.task('Discovering drives…',lambda _:backend.inventory(),loaded)
        def readSmart():
            disk,part=picker.currentData()
            def show(data):
                disk['health']=data
                picker.setItemData(picker.currentIndex(),(disk,part))
                present()
                status=drive(disk).state
                self.journal.add('check',{'REVIEW':'Review','PASS':'Completed','UNKNOWN':'Incomplete'}[status])
                if status=='UNKNOWN':stamp.setText('SMART unavailable. Check authorization, smartmontools and device support.')
            self.task('Requesting SMART measurements…',lambda _:backend.probes.smart(disk['name'],authorize=True),show,'check')
        def runCheck():
            disk,part=picker.currentData()
            def show(result):
                code,output=result
                state='PASS' if code==0 else 'REVIEW'
                summary='No errors reported by this check.' if code==0 else f'Check exited with code {code}. Review Details.'
                if code in (126,127) and not backend.WINDOWS:
                    state,summary='UNKNOWN','Authorization cancelled or unavailable.'
                self.journal.add('check',{'PASS':'Completed','REVIEW':'Review','UNKNOWN':'Incomplete'}[state])
                self.cards([Finding('Storage',part['name'],summary,state),drive(disk)],
                           part['name']+'   /   '+summary+'\n\n'+output)
                save.setEnabled(True)
            save.setEnabled(False)
            self.task('Checking '+part['name']+' read-only…',lambda _:backend.check(part),show,'check')
        scan()

    def verify(self):
        box=self.page('File checksum')
        expected=QLineEdit()
        expected.setPlaceholderText('Expected SHA-256   /   optional')
        expected.setAccessibleName('Expected SHA-256')
        box.addWidget(expected)
        def choose():
            target=expected.text().strip().lower()
            if target and not re.fullmatch('[a-f0-9]{64}',target):
                return self.notify('Enter 64 hexadecimal characters or leave the field empty to calculate a digest.')
            path,_=QFileDialog.getOpenFileName(self,'Select file')
            if not path:return
            def show(value):
                match=target==value
                status=('PASS' if match else 'REVIEW') if target else 'INFO'
                title=('Checksum matches' if match else 'Checksum mismatch') if target else 'SHA-256'
                self.cards([Finding('Storage',title,Path(path).name,status),
                            Finding('Storage','SHA-256',value[:32]+'\n'+value[32:])],value)
                self.journal.add('checksum','Review' if status=='REVIEW' else 'Completed')
                copy.setEnabled(True)
            copy.setEnabled(False)
            self.task('Reading file…',lambda progress:backend.checksum(path,progress),show,'checksum')
        buttons=row()
        buttons.addWidget(Key('CHOOSE FILE',choose,'folder',mini=True))
        copy=Key('COPY SHA-256',lambda:application_clipboard(self.readout.toPlainText()),'copy',mini=True)
        copy.setEnabled(False)
        buttons.addWidget(copy)
        box.addLayout(buttons)
        self.instructions('VERIFY A DOWNLOAD\nPaste a trusted SHA-256 digest above, then choose the file to compare.')


def application_clipboard(text):
    from PyQt6.QtWidgets import QApplication
    QApplication.clipboard().setText(text)


def run(app,window):
    from PyQt6 import sip
    window.show()
    code=app.exec()
    # Release the widget tree while Qt and the Python wrappers are still
    # intact. Leaving this to SIP's interpreter shutdown hook can crash.
    sip.delete(window)
    sip.delete(app)
    return code


if __name__=='__main__':
    app=application()
    sys.exit(run(app,Desktop()))
