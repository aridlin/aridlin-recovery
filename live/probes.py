"""Fixed read-only probes. Run on demand, never on opening the desktop."""
import json
import platform
import re
import subprocess
from pathlib import Path


def read(path):
    try:
        return path.read_text(errors='replace').strip()
    except OSError:
        return ''


def number(path):
    try:
        return int(read(path))
    except ValueError:
        return None


def command(*args, timeout=5):
    try:
        process = subprocess.run(args, capture_output=True, timeout=timeout,
                                 text=True, errors='replace', check=False)
        return process.returncode, process.stdout.strip()
    except (OSError, subprocess.TimeoutExpired):
        return -1, ''


def records(*args):
    status, text = command(*args)
    if status == 0:
        try:
            return json.loads(text)['blockdevices']
        except (ValueError, KeyError, TypeError):
            pass
    return []


def topology():
    return records('lsblk', '-Jb', '-e', '7,11', '-o',
                   'NAME,TYPE,SIZE,FSTYPE,START,TRAN,MODEL,RO,PKNAME,PARTTYPE')


def sensors(root):
    for folder in sorted((root/'hwmon').glob('hwmon*')):
        for value in sorted(folder.glob('temp[0-9]*_input')):
            prefix = value.name.split('_')[0]
            current = number(value)
            if current is None or not -50000 <= current <= 200000:
                continue
            name = read(folder/'name') or folder.name
            label = read(folder/(prefix+'_label')) or prefix
            limit = number(folder/(prefix+'_crit'))
            yield dict(name=name+' / '+label, current=current/1000,
                       critical=limit/1000 if limit and limit > 0 else None)


def batteries(root):
    for folder in sorted((root/'power_supply').glob('*')):
        if read(folder/'type') != 'Battery':
            continue
        health = None
        for unit in ('energy','charge'):
            full = number(folder/(unit+'_full'))
            design = number(folder/(unit+'_full_design'))
            if full and full > 0 and design and design > 0:
                health = round(100*full/design)
                break
        yield dict(name=folder.name, charge=number(folder/'capacity'),
                   health=health, status=read(folder/'status'),
                   cycles=number(folder/'cycle_count'))


def smart(name, *, authorize=False):
    # No device paths, flags or commands supplied by the UI. Do not start a test.
    if not re.fullmatch(r'(?:sd[a-z]+|nvme[0-9]+n[0-9]+|hd[a-z]+)',name):
        return {}
    prefix = ('/usr/bin/pkexec','/usr/bin/smartctl') if authorize else ('smartctl',)
    code, text = command(*prefix,'-j','-n','standby','-H','-A','/dev/'+name,timeout=90 if authorize else 8)
    if code < 0:
        return {}
    try:
        data = json.loads(text)
    except ValueError:
        return {}
    # smartctl uses nonzero exit bits for failing disks as well as errors.
    # Return only health measurements. Exclude serials, WWNs and command lines.
    result = dict(exit=code, passed=data.get('smart_status',{}).get('passed'),
                  temperature=data.get('temperature',{}).get('current'))
    log = data.get('nvme_smart_health_information_log',{})
    for field in ('critical_warning','media_errors','percentage_used','available_spare'):
        if field in log:
            result[field] = log[field]
    for attr in data.get('ata_smart_attributes',{}).get('table',[]):
        if attr.get('id') in (5,197,198):
            result[str(attr['id'])] = attr.get('raw',{}).get('value')
    return result


def collect(boot='', root=Path('/sys/class'), proc=Path('/proc')):
    fields = {}
    for line in read(proc/'cpuinfo').splitlines():
        key, _, value = line.partition(':')
        fields.setdefault(key.strip(),value.strip())
    memory = {key:int(val) for key,val in re.findall(
        r'^(MemTotal|MemAvailable):\s+(\d+)',read(proc/'meminfo'),re.M)}
    disks = topology()
    for disk in disks:
        if disk['type']=='disk' and '/dev/'+disk['name'] != boot:
            disk['health'] = smart(disk['name'])
    _, pci = command('lspci')
    _, usb = command('lsusb')
    return dict(kernel=platform.release(), cpu=fields.get('model name') or fields.get('Hardware'),
                threads=len(re.findall(r'^processor\s*:',read(proc/'cpuinfo'),re.M)),
                memory=memory, disks=disks, sensors=list(sensors(root)),
                batteries=list(batteries(root)), usb=usb.splitlines(),
                gpu=[s for s in pci.splitlines() if re.search('VGA|3D controller|Display controller',s)],
                links={p.name:read(p/'operstate') for p in sorted((root/'net').glob('*')) if p.name!='lo'},
                firmware='UEFI' if (root.parent/'firmware/efi').is_dir() else 'BIOS')


if __name__ == '__main__':
    print(json.dumps(collect()))
