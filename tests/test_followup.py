from itertools import product
from pathlib import Path
import re
import unittest

from live.followup import render


TEMPLATE = (Path(__file__).resolve().parents[1] / 'windows/Prepare-NTFS.bat').read_text(encoding='ascii')
SERIAL = '942C6D512C6D2FA6'


class FollowupTests(unittest.TestCase):
    def test_combinations(self):
        for repair, scan, shutdown in product((False, True), repeat=3):
            with self.subTest(repair=repair, scan=scan, shutdown=shutdown):
                data = render(TEMPLATE, serial=SERIAL.lower(), repair=repair, scan=scan, shutdown=shutdown)
                self.assertTrue(data.endswith(b'\r\n'))
                self.assertNotRegex(data.replace(b'\r\n', b''), rb'[\r\n]')
                text = data.decode('ascii')
                self.assertNotIn('rem @', text)
                self.assertNotIn('@SERIAL@', text)
                self.assertIn('0x' + SERIAL, text)
                self.assertIn('fsinfo ntfsinfo $drive', text)
                self.assertIn('DirtyBitSet -isnot [bool]', text)
                self.assertIn('if "%ERRORLEVEL%"=="11" goto dirty', text)
                self.assertEqual(' /f' in text.lower(), repair)
                self.assertEqual('Request CHKDSK repair' in text, repair)
                self.assertEqual(' /scan' in text, scan)
                self.assertEqual('online CHKDSK' in text, scan)
                self.assertEqual('shutdown' in text.lower(), shutdown)
                if shutdown:
                    self.assertIn('Shut down now?', text)
                    self.assertIn('call :status\r\nif not "%ERRORLEVEL%"=="10" goto unknown\r\n'
                                  '"%SYS%\\shutdown.exe" /s /t 0\r\n', text)
                self.assertTrue(set(re.findall(r'goto (\w+)', text)).issubset(
                    re.findall(r'^:(\w+)', text, re.MULTILINE)))

    def test_invalid_serial(self):
        for serial in ('', None, 'foo', SERIAL[:8], SERIAL+'\n', SERIAL[:-1]+'&', 'Ｇ'*16):
            with self.assertRaises(ValueError):
                render(TEMPLATE, serial=serial, repair=True, scan=True, shutdown=True)

    def test_malformed_input(self):
        with self.assertRaises(ValueError):
            render(TEMPLATE, serial=SERIAL, repair='false', scan=True, shutdown=True)
        for text in (TEMPLATE.replace('@SERIAL@', ''), TEMPLATE + 'rem @scan\n', 'hello'):
            with self.assertRaises(ValueError):
                render(text, serial=SERIAL, repair=True, scan=True, shutdown=True)
