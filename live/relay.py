"""Console-wide revocation for the temporary live Linux SSH grant."""
from pathlib import Path

from PyQt6.QtCore import QProcess, Qt, pyqtSignal
from PyQt6.QtWidgets import QMessageBox
from instruments import Key


class RelaySwitch(Key):
    changed = pyqtSignal()
    captions = {'off': '', 'authorized': 'SSH ON  /  DISABLE',
                'stopping': 'STOPPING SSH', 'retry': 'RETRY SSH STOP'}
    details = {'off': 'DISABLED', 'authorized': 'KEY AUTHORIZED   /   relay',
               'stopping': 'STOPPING', 'retry': 'STOP UNVERIFIED'}

    def __init__(self, parent, helper, runtime=Path('/run')):
        super().__init__('', self.stop, 'close', primary=True, mini=True)
        self.setParent(parent)
        self.helper = helper
        self.runtime = runtime
        self.state = None
        self.stopping = False
        self.failed = False
        self.setFixedWidth(193)
        self.setFocusPolicy(Qt.FocusPolicy.TabFocus)
        self.setToolTip('Disable live Linux SSH, revoke the key and close relay sessions')
        # A separate job keeps Stop available while the console runs a disk check.
        self.process = QProcess(self)
        self.process.setProcessChannelMode(QProcess.ProcessChannelMode.MergedChannels)
        self.process.finished.connect(self.finished)
        self.process.errorOccurred.connect(self.error)
        self.refresh()

    def refresh(self):
        if self.stopping:
            state = 'stopping'
        elif self.failed or (self.runtime/'arid.ssh-stopping').exists():
            state = 'retry'
        elif (self.runtime/'arid.authorized').exists():
            state = 'authorized'
        else:
            state = 'off'
        if self.state == state:
            return
        self.state = state
        self.setText(self.captions[state])
        self.setAccessibleName(self.text())
        self.setEnabled(not self.stopping)
        self.setVisible(state != 'off')
        self.changed.emit()

    def stop(self):
        if self.stopping or self.state == 'off':
            return
        self.stopping = True
        self.refresh()
        self.process.start('pkexec', [self.helper, 'ssh-off'])

    def error(self, error):
        if error == QProcess.ProcessError.FailedToStart:
            self.complete(self.process.errorString())

    def finished(self, code, status):
        result = bytes(self.process.readAllStandardOutput()).decode(errors='replace').strip()
        ok = code == 0 and status == QProcess.ExitStatus.NormalExit
        self.complete('' if ok else result or 'Retry or restart the live system.')

    def complete(self, error):
        self.stopping = False
        self.failed = bool(error)
        self.refresh()
        if error:
            QMessageBox.warning(self.window(), 'SSH shutdown unverified', error)
