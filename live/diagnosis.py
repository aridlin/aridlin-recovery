"""Rendering-independent health findings for desktop, report and preview."""
from dataclasses import dataclass
from datetime import datetime
import json


@dataclass(frozen=True)
class Finding:
    group: str
    title: str
    detail: str
    state: str = 'INFO'


def size(value):
    for unit in ('B','KiB','MiB','GiB','TiB','PiB'):
        if value < 1024 or unit == 'PiB':
            return f'{value:.1f} {unit}'
        value /= 1024


def drive(d):
    data = d['health']
    name = '  /  '.join(filter(None,[d['name'],d.get('model'),size(d['size'])]))
    if 'windows' in data:
        status=data['windows'] or 'Unknown'
        state={'Healthy':'PASS','Warning':'REVIEW','Unhealthy':'REVIEW'}.get(status,'UNKNOWN')
        return Finding('Storage',name,'Windows storage health   /   '+status,state)
    facts, warnings = [], []
    if data.get('passed') is False or data.get('exit',0) & 8:
        warnings.append('SMART failure')
    elif data.get('passed') is True:
        facts.append('SMART passed')
    for key,label in (('critical_warning','NVMe warning mask'),('media_errors','media errors'),
                      ('5','reallocated sectors'),('197','pending sectors'),('198','uncorrectable sectors')):
        if data.get(key):
            warnings.append(f'{label} {data[key]}')
    if data.get('exit',0) & 0xf0:
        warnings.append('Review SMART history')
    if data.get('percentage_used') is not None:
        value = data['percentage_used']
        (warnings if value >= 100 else facts).append(f'{value}% endurance used')
    if data.get('available_spare') is not None:
        facts.append(f"{data['available_spare']}% spare")
    if data.get('temperature') is not None:
        facts.append(f"{data['temperature']} °C")
    incomplete = data.get('passed') is None or data.get('exit',0) & 7
    if incomplete:
        facts.append('SMART incomplete or unavailable')
    if warnings:
        facts.append('Prioritize imaging before repairs.')
    state = 'REVIEW' if warnings else 'UNKNOWN' if incomplete else 'PASS'
    return Finding('Storage',name,'   ·   '.join(warnings+facts),state)


def findings(data):
    yield Finding('System',data.get('cpu') or 'CPU unavailable',
                  f"{data['threads']} threads   /   {data['firmware']}   /   {data.get('os','Linux')} {data['kernel']}",
                  'INFO' if data.get('cpu') else 'UNKNOWN')
    mem = data['memory']
    if 'MemTotal' in mem and 'MemAvailable' in mem:
        total,free = mem['MemTotal']*1024,mem['MemAvailable']*1024
        yield Finding('System','RAM   /   '+size(total),size(free)+' available   ·   Integrity requires a memory test.',
                      'REVIEW' if free < 256*1024**2 else 'INFO')
    else:
        yield Finding('System','RAM','Memory counters unavailable','UNKNOWN')
    for gpu in data['gpu']:
        yield Finding('System','Graphics',gpu)
    if not data['gpu']:
        yield Finding('System','Graphics','No PCI display controller reported','UNKNOWN')
    disks = [d for d in data['disks'] if 'health' in d]
    if not disks:
        yield Finding('Storage','Drive health','No eligible disk reported','UNKNOWN')
    for disk in disks:
        yield drive(disk)
    for s in data['sensors']:
        limit = s['critical']
        text = f"{s['current']:.1f} °C"
        if limit is not None:
            text += f'   /   Critical {limit:g} °C'
        yield Finding('Thermal',s['name'],text,
                      'REVIEW' if limit is not None and s['current'] >= limit else 'INFO')
    if not data['sensors']:
        yield Finding('Thermal','Temperature','No sensor readings available','UNKNOWN')
    for b in data['batteries']:
        health = b['health']
        detail = [b['status']]
        if b['charge'] is not None:
            detail.append(f"{b['charge']}% charge")
        if b['cycles'] is not None:
            detail.append(f"{b['cycles']} cycles")
        detail.append('Design capacity unavailable' if health is None else f'{health}% of design capacity')
        yield Finding('Power',b['name'],'   ·   '.join(filter(None,detail)),
                      'UNKNOWN' if health is None else 'REVIEW' if health < 80 else 'INFO')
    if not data['batteries']:
        yield Finding('Power','Battery','No battery reported')
    for name,state in data['links'].items():
        yield Finding('Network',name,'Link   /   '+(state or 'unknown'))
    if not any(state=='up' for state in data['links'].values()):
        yield Finding('Network','Offline','No active link. Check the cable or Wi-Fi if a connection is needed.')
    for line in data['usb']:
        bus, _, name = line.partition(' ID ')
        yield Finding('USB',bus.rstrip(':'),name or 'Unidentified device')
    if not data['usb']:
        yield Finding('USB','USB devices','No USB inventory reported','UNKNOWN')


class Scan:
    def __init__(self,data):
        self.data = data
        self.time = datetime.now().astimezone().isoformat(timespec='seconds')
        order = ['REVIEW','UNKNOWN','PASS','INFO']
        self.items = sorted(findings(data), key=lambda f:order.index(f.state))
        self.warnings = sum(f.state=='REVIEW' for f in self.items)
        self.unknown = sum(f.state=='UNKNOWN' for f in self.items)

    def report(self):
        lines = ['ARIDLIN  /  SYSTEM DIAGNOSIS',self.time,
                 f'{self.warnings} warnings    {self.unknown} unavailable', '']
        for f in self.items:
            lines.extend([f'[{f.state}] {f.group}  /  {f.title}',f.detail,''])
        return '\r\n'.join(lines)

    def details(self):
        return json.dumps(self.data,indent=2,ensure_ascii=False)
