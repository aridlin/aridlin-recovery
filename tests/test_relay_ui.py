"""Verify the console-wide live SSH switch without starting any process."""
import os
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import patch

os.environ.setdefault('QT_QPA_PLATFORM', 'offscreen')
from PyQt6.QtCore import QProcess
from PyQt6.QtWidgets import QApplication, QMessageBox, QWidget

with patch.object(sys, 'path', [str(Path(__file__).parents[1]/'live'), *sys.path]):
    from relay import RelaySwitch


class RelayTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = QApplication.instance() or QApplication([])

    def setUp(self):
        scratch = tempfile.TemporaryDirectory()
        self.addCleanup(scratch.cleanup)
        self.parent = QWidget()
        self.addCleanup(self.parent.close)
        self.parent.show()
        runtime = Path(scratch.name)
        self.key = runtime/'arid.authorized'
        self.pending = runtime/'arid.ssh-stopping'
        self.button = RelaySwitch(self.parent, 'test-helper', runtime)

    def test_key_activates_switch_and_stop_runs_once(self):
        self.assertFalse(self.button.isVisible())
        self.key.touch()
        self.button.refresh()
        self.assertTrue(self.button.isVisible())
        self.assertIn('DISABLE', self.button.text())
        with patch.object(self.button.process, 'start') as start:
            self.button.click()
            self.button.click()
            start.assert_called_once_with('pkexec', ['test-helper', 'ssh-off'])
        self.key.unlink()
        self.button.refresh()
        self.assertTrue(self.button.isVisible())
        self.assertFalse(self.button.isEnabled())
        self.button.finished(0, QProcess.ExitStatus.NormalExit)
        self.assertFalse(self.button.isVisible())

    def test_incomplete_stop_remains_actionable(self):
        self.pending.touch()
        self.button.refresh()
        self.assertEqual(self.button.state, 'retry')
        with patch.object(self.button.process, 'start'), patch.object(QMessageBox, 'warning') as warning:
            self.button.click()
            self.button.error(QProcess.ProcessError.FailedToStart)
            warning.assert_called_once()
            self.pending.unlink()
            self.button.refresh()
            self.assertTrue(self.button.isVisible())
            self.assertTrue(self.button.isEnabled())
            self.assertIn('RETRY', self.button.text())
            self.button.click()
            self.button.finished(0, QProcess.ExitStatus.NormalExit)
            self.assertFalse(self.button.isVisible())
