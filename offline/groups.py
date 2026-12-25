"""Read local Administrators membership from an offline SAM hive.

SAM field-layout reference: Petter Nordahl-Hagen's chntpw/sam.h (LGPL-2.1),
https://github.com/rescatux/chntpw/blob/master/sam.h.
"""
import struct
from .registry import HiveError


def _sid(data, offset=0):
    if offset + 8 > len(data) or data[offset] != 1 or data[offset+1] > 15:
        raise HiveError('Invalid SID.')
    end = offset + 8 + data[offset+1]*4
    if end > len(data): raise HiveError('Truncated SID.')
    return data[offset:end], end


def local_administrators(hive):
    account = hive.path(['SAM','Domains','Account'])
    off, size = hive.value_span(account, 'V')
    domain = hive.data[off:off+size]
    if len(domain) < 0x40: raise HiveError('Unsupported domain account record.')
    sid_offset = hive.u32(domain, 0x38) + 0x40
    domain_sid, _ = _sid(domain, sid_offset)
    alias = hive.path(['SAM','Domains','Builtin','Aliases','00000220'])
    off, size = hive.value_span(alias, 'C')
    record = hive.data[off:off+size]
    if len(record) < 0x34 or hive.u32(record, 0) != 0x220:
        raise HiveError('Unsupported Administrators group record.')
    members_offset = hive.u32(record, 0x28) + 0x34
    members_size = hive.u32(record, 0x2c)
    count = hive.u32(record, 0x30)
    if members_offset + members_size > len(record) or count > 100000:
        raise HiveError('Invalid Administrators member list.')
    data = record[members_offset:members_offset+members_size]
    result = set(); seen = set(); position = 0
    for _ in range(count):
        member, position = _sid(data, position)
        if member in seen: raise HiveError('Duplicate Administrators group member.')
        seen.add(member)
        if (len(member) == len(domain_sid)+4 and member[0] == domain_sid[0]
                and member[1] == domain_sid[1]+1 and member[2:-4] == domain_sid[2:]):
            result.add(struct.unpack_from('<I', member, len(member)-4)[0])
    if position != len(data): raise HiveError('Administrators member list length mismatch.')
    return result
