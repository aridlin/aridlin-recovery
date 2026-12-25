"""Render the selected Windows checks into a volume-specific follow-up."""
import re


def render(template: str, *, repair: bool, scan: bool, shutdown: bool, serial: str) -> bytes:
    if not isinstance(serial, str) or not re.fullmatch(r'[0-9A-Fa-f]{16}', serial):
        raise ValueError('A 16-digit NTFS volume serial is required.')
    if not all(type(value) is bool for value in (repair, scan, shutdown)):
        raise ValueError('Expected boolean follow-up options.')
    if template.count('@SERIAL@') != 1:
        raise ValueError('Missing or ambiguous NTFS serial check.')
    options = dict(repair=repair, scan=scan, shutdown=shutdown, stay=not shutdown)
    seen = set()
    section = None
    lines = []
    for line in template.splitlines():
        if line.startswith('rem @'):
            key = line[5:]
            if key == 'end' and section:
                section = None
            elif section is None and key in options:
                section = key
                seen.add(key)
            else:
                raise ValueError('Invalid follow-up section.')
        elif section is None or options[section]:
            lines.append(line.replace('@SERIAL@', serial.upper()))
    if section or seen != set(options):
        raise ValueError('Incomplete follow-up template.')
    return ('\r\n'.join(lines) + '\r\n').encode('ascii')
