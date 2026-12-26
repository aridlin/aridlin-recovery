"""An opt-in bounded memory test, run as the desktop user."""
from PyQt6.QtCore import QProcess, QTimer
from PyQt6.QtWidgets import QPlainTextEdit
from ntfs_ui import Sheet
from instruments import Key, leaf


def run(parent,available_kib,simulate=False):
    box=Sheet(parent,'Memory test')
    limit=min(128,available_kib//8192)
    if limit < 16:
        box.text('Insufficient memory for the sample. Close other programs first.')
        box.box.addWidget(Key('BACK',box.reject,'back'))
        box.exec()
        box.deleteLater()
        return
    box.text(f'Test {limit} MiB in one pass. This samples available RAM and cannot rule out faults elsewhere.')
    state=box.text('READY',leaf)
    output=QPlainTextEdit()
    output.setReadOnly(True)
    output.setMaximumBlockCount(120)
    output.setTabChangesFocus(True)
    output.setFixedHeight(118)
    box.box.addWidget(output)
    process=QProcess(box)
    process.setProcessChannelMode(QProcess.ProcessChannelMode.MergedChannels)
    def read():
        value=bytes(process.readAllStandardOutput()).decode(errors='replace')
        if value.strip():
            output.appendPlainText(value.replace('\b','').strip()[-512:])
    def finished(code,status):
        read()
        if status!=QProcess.ExitStatus.NormalExit or code<0:
            state.setText('TEST INTERRUPTED')
        elif code==0:
            state.setText(f'PASS   /   {limit} MiB sampled')
        elif code & 6:
            state.setText('REVIEW   /   Memory errors detected')
        else:
            state.setText('INCOMPLETE   /   Could not test memory')
        launch.setText('CLOSE')
        cancel.hide()
        launch.setEnabled(True)
        launch.setFocus()
    def start():
        if launch.text()=='CLOSE':
            return box.accept()
        state.setText('TESTING   /   1 PASS')
        launch.setEnabled(False)
        cancel.setText('STOP')
        cancel.setFocus()
        if simulate:
            output.setPlainText('Address lines   /   Random values   /   Walking bits')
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
    launch=Key('START TEST',start,'play')
    launch.setAutoDefault(False)
    box.box.addWidget(launch)
    box.box.addWidget(cancel)
    cancel.setFocus()
    box.exec()
    timer.stop()
    if process.state()!=QProcess.ProcessState.NotRunning:
        process.kill()
        process.waitForFinished(2000)
    box.deleteLater()
