import sys
import unittest
from pathlib import Path
from unittest.mock import patch

with patch.object(sys, 'path', [str(Path(__file__).parents[1] / 'live'), *sys.path]):
    try:
        from statusviews import interfaces, inventory
    except ModuleNotFoundError as e:
        if e.name != 'PyQt6':
            raise
        raise unittest.SkipTest('PyQt6 is required for the status view module')


class StatusViews(unittest.TestCase):
    def test_escaped_profile_and_extra_links(self):
        devices = r'eth0:ethernet:connected:Lab\:A\\B'
        ips = 'eth0@if2 UP 192.0.2.42/24 fe80::42/64\ntun0 UNKNOWN 198.51.100.1/32'
        data = interfaces(devices, ips)
        self.assertEqual(data['eth0'], ('ethernet','connected',r'Lab:A\B',
                                        ['192.0.2.42/24','fe80::42/64']))
        self.assertEqual(data['tun0'][3], ['198.51.100.1/32'])

    def test_inventory(self):
        drives, pci, usb = inventory(
            '01:01.0 VGA compatible controller: Virtual GPU',
            '{"blockdevices":[{"name":"sda","size":"40G","tran":null,"model":null}]}',
            'Bus 002 Device 001: ID 0000:0001 Virtual USB')
        self.assertEqual(drives, [('sda', 'Block device', '40G')])
        self.assertEqual(pci, [('VGA', 'Virtual GPU', '01:01.0')])
        self.assertEqual(usb, [('002 / 001', 'Virtual USB', '0000:0001')])

    def test_missing_commands(self):
        self.assertEqual(inventory('', '', ''), ([], [], []))
        self.assertEqual(interfaces('', ''), {})
