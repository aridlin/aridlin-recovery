"""Experimental local account enabled-state planner; does not write files.

SAM field-layout reference: Petter Nordahl-Hagen's chntpw/sam.h (LGPL-2.1),
https://github.com/rescatux/chntpw/blob/master/sam.h.
"""
import struct
from .registry import Hive, HiveError
from .groups import local_administrators


def account_flags(hive, rid):
    key=hive.path(['SAM','Domains','Account','Users',f'{rid:08X}'])
    start,size=hive.value_span(key,'F');data=hive.data[start:start+size]
    if len(data)<0x50 or Hive.u32(data,0x30)!=rid:
        raise HiveError('Unsupported local account record.')
    flags=struct.unpack_from('<H',data,0x38)[0]
    if not flags & 0x10 or flags & (0x40|0x80|0x100):
        raise HiveError('Only normal local accounts are supported.')
    return start, flags


def plan(path, rid, expected_name, enable):
    if not isinstance(enable, bool) or not isinstance(rid, int) or not 0 < rid <= 0xffffffff:
        raise HiveError('Invalid account operation.')
    hive=Hive(path)
    if sum(u['rid']==rid and u['name']==expected_name for u in hive.local_users()) != 1:
        raise HiveError('Account name and RID do not match.')
    if hive.has_online_markers(rid): raise HiveError('A linked online account is not supported.')
    start,flags=account_flags(hive,rid)
    if not enable:
        administrators=local_administrators(hive)
        if rid in administrators and not any(not (account_flags(hive, other)[1] & 0x401) for other in administrators if other != rid):
            raise HiveError('Refusing to disable the last enabled, unlocked local administrator.')
    changed=flags & ~1 if enable else flags | 1
    if changed==flags: raise HiveError('Account is already in that state.')
    output=bytearray(hive.data);struct.pack_into('<H',output,start+0x38,changed)
    return bytes(output)
