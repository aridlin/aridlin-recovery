"""One bounded memory sample. This runs as the desktop user."""
import re
import resource
from PyQt6.QtCore import QProcess, QTimer
from PyQt6.QtWidgets import QPlainTextEdit
from ntfs_ui import Sheet
from instruments import Key, Meter, leaf


def sample_limit(available_kib,lock_bytes):
    limit=min(128,available_kib//8192)
    if lock_bytes!=resource.RLIM_INFINITY:
        limit=min(limit,lock_bytes//1048576)
    return limit


def allocation(text):
    # memtester can retry with a smaller allocation and still exit successfully.
    matches=re.findall(r'^got\s+\d+MB\s+\((\d+) bytes\), trying mlock \.\.\.locked\.$',text,re.M)
    return int(matches[-1]) if matches else 0


def run(parent,available_kib,simulate=False):
    box=Sheet(parent,'Memory test')
    lock=resource.RLIM_INFINITY if simulate else resource.getrlimit(resource.RLIMIT_MEMLOCK)[0]
    limit=sample_limit(available_kib,lock)
    if limit < 1:
        box.text('Less than 1 MiB available for a locked sample. Check free RAM and the memory lock limit.')
        box.box.addWidget(Key('BACK',box.reject,'back'))
        box.exec()
        box.deleteLater()
        return
    box.text(f'Test {limit} MiB in one pass. This samples available RAM and cannot rule out faults elsewhere.')
    state=box.text('READY',leaf)
    meter=Meter()
    box.box.addWidget(meter)
    output=QPlainTextEdit()
    output.setReadOnly(True)
    output.setTabChangesFocus(True)
    output.setFixedHeight(118)
    output.hide()
    box.box.addWidget(output)
    process=QProcess(box)
    process.setProcessChannelMode(QProcess.ProcessChannelMode.MergedChannels)
    log=bytearray()
    stopped=False
    def read():
        log.extend(bytes(process.readAllStandardOutput()))
        del log[:-131072]
        # memtester repaints progress with backspaces. Extract the current
        # named test and keep the bounded text log for the details view.
        names=re.findall(rb'^\s+([A-Za-z0-9 -]+?)\s+:',log,re.M)
        if names:
            state.setText('TESTING   /   '+names[-1].decode().strip().upper())
    def finished(code,status):
        read()
        if stopped:
            parent.journal.add('memory','Stopped')
            return
        text=re.sub('[^\n]\x08','',log.decode(errors='replace')).replace('\x08','')
        output.setPlainText(text)
        details.show()
        meter.set(0)
        tested=limit*1048576 if simulate else allocation(text)
        outcome='Incomplete'
        if status!=QProcess.ExitStatus.NormalExit or code<0:
            state.setText('INCOMPLETE   /   Memory tester unavailable or interrupted')
        elif code==0 and tested==limit*1048576:
            outcome='Completed'
            meter.set(1)
            state.setText(f'PASS   /   {limit} MiB sampled')
        elif code & 6:
            outcome='Review'
            state.setText('REVIEW   /   Memory errors detected')
        elif code==0 and tested:
            state.setText(f'INCOMPLETE   /   {tested//1024} of {limit*1024} KiB sampled')
        else:
            state.setText('INCOMPLETE   /   Could not verify the full sample')
        parent.journal.add('memory',outcome)
        launch.setText('CLOSE')
        cancel.hide()
        launch.setEnabled(True)
        launch.setFocus()
    def start():
        if launch.text()=='CLOSE':
            return box.accept()
        state.setText('TESTING   /   1 PASS')
        meter.set(-1)
        launch.setEnabled(False)
        cancel.setText('STOP')
        cancel.setFocus()
        if simulate:
            log.extend(b'Address lines   /   Random values   /   Walking bits')
            timer.start(950)
        else:
            process.start('memtester',[str(limit)+'M','1'])
    timer=QTimer(box)
    timer.setSingleShot(True)
    timer.timeout.connect(lambda:finished(0,QProcess.ExitStatus.NormalExit))
    process.readyReadStandardOutput.connect(read)
    process.finished.connect(finished)
    process.errorOccurred.connect(lambda error:finished(-1,None) if error==QProcess.ProcessError.FailedToStart else None)
    cancel=Key('CANCEL',box.reject,'close')
    details=Key('DETAILS',lambda:output.setVisible(output.isHidden()),'file',mini=True)
    details.hide()
    launch=Key('START TEST',start,'play')
    launch.setAutoDefault(False)
    box.box.addWidget(details)
    box.box.addWidget(launch)
    box.box.addWidget(cancel)
    cancel.setFocus()
    box.exec()
    stopped=True
    if timer.isActive():
        timer.stop()
        parent.journal.add('memory','Stopped')
    if process.state()!=QProcess.ProcessState.NotRunning:
        process.kill()
        process.waitForFinished(2000)
    box.deleteLater()
