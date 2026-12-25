"""Exercise the actual helper against scratch state and simulated service commands."""
import contextlib
import fcntl
import io
import os
from pathlib import Path
import runpy
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch


HELPER = Path(__file__).parents[1] / 'overlay/usr/local/bin/arid-helper'


class RevocationTests(unittest.TestCase):
    def setUp(self):
        scratch = tempfile.TemporaryDirectory()
        self.addCleanup(scratch.cleanup)
        self.root = Path(scratch.name)
        (self.root / 'arid').mkdir()
        (self.root / 'arid/device').write_text('sample')
        self.key = self.root / 'arid.authorized'
        self.pending = self.root / 'arid.ssh-stopping'
        self.actions = []
        self.state = 'inactive'
        self.processes = 1  # pgrep found no relay processes
        self.fail = set()

    def command(self, cmd, **kwargs):
        self.actions.append(cmd[:2])
        if cmd[:2] == ('systemctl', 'stop'):
            self.assertFalse(self.key.exists())
            self.assertTrue(self.pending.exists())
        if cmd[:2] == ('systemctl', 'start'):
            self.assertTrue(self.key.exists())
        if cmd[:2] in self.fail:
            raise subprocess.CalledProcessError(1, cmd)
        return self.state if cmd[:2] == ('systemctl', 'show') else 'sample'

    def probe(self, cmd, **kwargs):
        self.assertEqual(cmd, ['pgrep', '-u', 'relay'])
        return subprocess.CompletedProcess(cmd, self.processes)

    def invoke(self, action, success=True):
        output = io.StringIO()
        with patch.dict(os.environ), patch('os.umask'), patch('os.chdir'), \
                patch('pathlib.Path', side_effect=lambda p: self.root / Path(p).relative_to('/run')), \
                patch.object(sys, 'argv', [str(HELPER), action]), \
                patch.object(sys, 'stdin', buffer=io.BytesIO(b'ssh-ed25519 TEST')), \
                patch('subprocess.check_output', side_effect=self.command), \
                patch('subprocess.run', side_effect=self.probe), patch('time.sleep'), \
                contextlib.redirect_stdout(output), self.assertRaises(SystemExit) as exit:
            runpy.run_path(str(HELPER))
        self.assertEqual(exit.exception.code, None if success else 1, output.getvalue())
        return output.getvalue()

    def test_removes_key_before_stopping_and_handles_absent_login(self):
        self.key.touch()
        self.fail.add(('loginctl', 'terminate-user'))
        self.assertIn('disabled', self.invoke('ssh-off'))
        self.assertIn(('loginctl', 'terminate-user'), self.actions)
        self.assertFalse(self.pending.exists())
        self.invoke('ssh-off')  # repeatable

    def test_failed_service_stop_still_ends_sessions_and_requires_retry(self):
        self.key.touch()
        self.fail.add(('systemctl', 'stop'))
        self.state = 'active'
        self.assertIn('has not stopped', self.invoke('ssh-off', False))
        self.assertIn(('loginctl', 'terminate-user'), self.actions)
        self.assertTrue(self.pending.exists())
        self.state = 'inactive'
        self.fail.clear()
        self.assertIn('Stop the current session', self.invoke('ssh-on', False))
        self.assertNotIn(('systemctl', 'start'), self.actions)
        self.invoke('ssh-off')
        self.assertFalse(self.pending.exists())

    def test_live_or_unverifiable_processes_keep_stop_available(self):
        for self.processes, detail in ((0, 'still running'), (2, 'Could not check')):
            self.assertIn(detail, self.invoke('ssh-off', False))
            self.assertTrue(self.pending.exists())

    def test_unavailable_service_state_is_not_treated_as_stopped(self):
        self.fail.add(('systemctl', 'show'))
        self.assertIn('Could not verify', self.invoke('ssh-off', False))
        self.assertTrue(self.pending.exists())

    def test_failed_start_rolls_back_key_and_stops_service(self):
        for action in ('start', 'is-active'):
            self.actions.clear()
            self.fail = {('systemctl', action)}
            self.invoke('ssh-on', False)
            self.assertIn(('systemctl', 'stop'), self.actions)
            self.assertFalse(self.key.exists())
            self.assertFalse(self.pending.exists())

    def test_start_cannot_queue_behind_revocation(self):
        with (self.root / 'arid.ssh-lock').open('a') as lock:
            fcntl.flock(lock, fcntl.LOCK_EX)
            self.assertIn('already changing', self.invoke('ssh-on', False))
        self.assertEqual(self.actions, [])
        self.assertFalse(self.key.exists())
