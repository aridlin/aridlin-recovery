"""Experimental offline SAM password-clear planner; no file writes.

This produces candidate bytes only. Do not deploy until supported Windows
versions, hive logs, metadata-preserving writes and rollback are validated.
The V-record layout was documented by Petter Nordahl-Hagen in chntpw/sam.h
(LGPL-2.1); the on-disk fields are independently parsed here.
"""
import struct
from .registry import Hive, HiveError


def plan(path, rid, expected_name):
    if not isinstance(rid, int) or not 0 < rid <= 0xffffffff:
        raise HiveError('Invalid account identifier.')
    hive = Hive(path)
    matches = [u for u in hive.local_users() if u['rid'] == rid and u['name'] == expected_name]
    if len(matches) != 1:
        raise HiveError('Account name and RID do not identify one local account.')
    key = hive.path(['SAM','Domains','Account','Users',f'{rid:08X}'])
    if hive.has_online_markers(rid):
        raise HiveError('A linked online account is not supported.')
    start, size = hive.value_span(key, 'V')
    record = hive.data[start:start+size]
    if len(record) < 0xcc: raise HiveError('Unsupported account record.')
    name_offset = Hive.u32(record, 0x0c) + 0xcc
    name_size = Hive.u32(record, 0x10)
    if name_size == 0 or name_size % 2 or name_offset+name_size > len(record):
        raise HiveError('Invalid account name field.')
    try: actual = record[name_offset:name_offset+name_size].decode('utf-16le')
    except UnicodeError as exc: raise HiveError('Invalid account name encoding.') from exc
    if actual != expected_name: raise HiveError('Account records disagree about the user name.')
    for pos in (0x9c, 0xa8):
        offset, length = Hive.u32(record, pos), Hive.u32(record, pos+4)
        if offset + 0xcc + length > len(record): raise HiveError('Invalid password field.')
    new = bytearray(hive.data)
    struct.pack_into('<I', new, start+0xa0, 0)
    struct.pack_into('<I', new, start+0xac, 0)
    return bytes(new)
