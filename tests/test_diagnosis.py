import os
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import patch

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/'live'))
sys.path.insert(1,str(ROOT/'preview'))
from diagnosis import Scan, drive
from samples import system
import probes


class DiagnosisTests(unittest.TestCase):
    def test_memory_lock_limit_and_reduced_sample(self):
        from memorytest import allocation, sample_limit
        import resource
        self.assertEqual(sample_limit(16*8192,8*1048576),8)
        self.assertEqual(sample_limit(16*8192,resource.RLIM_INFINITY),16)
        self.assertEqual(sample_limit(16*8192,0),0)
        retry='got  16MB (16777216 bytes), trying mlock ...too many pages, reducing...\n'
        self.assertEqual(allocation(retry),0)
        self.assertEqual(allocation(retry+'got  8MB (8388608 bytes), trying mlock ...locked.\n'),8388608)

    def test_bad_sectors_overrule_pass(self):
        scan = Scan(system())
        self.assertEqual((scan.warnings,scan.unknown),(1,1))
        self.assertIn('pending sectors',scan.items[0].detail)
        self.assertIn('Prioritize imaging',scan.report())
        self.assertIn('8% endurance used',scan.report())

    def test_partial_smart_and_missing_sensors(self):
        d = system()
        d['sensors'] = []
        d['disks'][0]['health']['exit'] = 4
        self.assertEqual(drive(d['disks'][0]).state,'UNKNOWN')
        self.assertIn('No sensor readings',Scan(d).report())
        d['disks'][0]['health'] = dict(exit=0,passed=True,media_errors=3)
        self.assertEqual(drive(d['disks'][0]).state,'REVIEW')

    def test_read_only_probe_and_redaction(self):
        with patch.object(probes,'command',return_value=(8,'{"serial_number":"secret","smart_status":{"passed":false}}')) as call:
            self.assertEqual(probes.smart('../sda'),{})
            call.assert_not_called()
            result=probes.smart('nvme0n1')
            self.assertIs(result['passed'],False)
            self.assertNotIn('secret',str(result))
            self.assertEqual(call.call_args.args,('smartctl','-j','-n','standby','-H','-A','/dev/nvme0n1'))

    def test_temperature_and_battery(self):
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp)
            for path,value in {'hwmon/hwmon0/temp1_input':81000,'hwmon/hwmon0/temp1_crit':80000,
                               'power_supply/BAT0/type':'Battery','power_supply/BAT0/charge_full':32,
                               'power_supply/BAT0/charge_full_design':50}.items():
                (root/path).parent.mkdir(exist_ok=True,parents=True)
                (root/path).write_text(str(value))
            d=system()
            d.update(sensors=list(probes.sensors(root)),batteries=list(probes.batteries(root)))
            scan=Scan(d)
            self.assertIn('64% of design',scan.report())
            self.assertEqual(scan.warnings,3)
