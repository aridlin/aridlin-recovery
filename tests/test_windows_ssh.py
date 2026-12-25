from pathlib import Path
import shutil
import subprocess
import tempfile
import unittest


class WindowsSshTests(unittest.TestCase):
    @unittest.skipUnless(shutil.which('mcs') and shutil.which('mono'), 'requires Mono')
    def test_service_states(self):
        root = Path(__file__).resolve().parents[1]
        with tempfile.TemporaryDirectory() as work:
            program = Path(work) / 'SshServerTests.exe'
            subprocess.run(['mcs', '-sdk:4.7.2', '-warnaserror', '-r:System.Management',
                            '-out:' + str(program), root / 'windows/SshServer.cs',
                            root / 'tests/SshServerTests.cs'], check=True, timeout=30)
            subprocess.run(['mono', program], check=True, timeout=10)
