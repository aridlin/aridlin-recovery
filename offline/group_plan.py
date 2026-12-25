"""Experimental SAM Administrators membership planner using libhivex.

Writes a candidate hive to a separate file only. It is not connected to the
live console until Windows compatibility and safe rollback are verified.
SAM field-layout reference: Petter Nordahl-Hagen's chntpw/sam.h (LGPL-2.1),
https://github.com/rescatux/chntpw/blob/master/sam.h.
"""
import struct
from pathlib import Path
import hivex
from offline.registry import Hive, HiveError
from offline.groups import _sid, local_administrators
from offline.account_plan import account_flags


def _sid_string(sid):
    auth = int.from_bytes(sid[2:8], 'big')
    parts = struct.unpack_from('<' + 'I'*sid[1], sid, 8)
    return 'S-%d-%d%s' % (sid[0], auth, ''.join('-%d' % n for n in parts))


def _key(h, path):
    node=h.root()
    for component in path:
        node=h.node_get_child(node,component)
        if not node: raise HiveError('Missing registry key: '+component)
    return node


def plan(source, output, rid, expected_name, add=True):
    source, output = Path(source), Path(output)
    if output.exists() or source.resolve() == output.resolve():
        raise HiveError('Candidate destination must be a new file.')
    original=Hive(source)
    if sum(u['rid']==rid and u['name']==expected_name for u in original.local_users()) != 1:
        raise HiveError('Account identity does not match.')
    if original.has_online_markers(rid): raise HiveError('A linked online account is not supported.')
    existing=local_administrators(original)
    if (rid in existing) == add: raise HiveError('Requested membership is already in that state.')
    if not add and not (account_flags(original, rid)[1] & 0x401):
        if not any(not (account_flags(original, other)[1] & 0x401) for other in existing if other != rid):
            raise HiveError('Refusing to remove the last enabled, unlocked local administrator.')
    account=original.path(['SAM','Domains','Account']);off,size=original.value_span(account,'V')
    domain=original.data[off:off+size];base,_=_sid(domain,original.u32(domain,0x38)+0x40)
    if base[1]>=15: raise HiveError('Unsupported domain SID.')
    member=bytes([base[0],base[1]+1])+base[2:]+struct.pack('<I',rid)
    h=hivex.Hivex(str(source),write=True)
    alias=_key(h,['SAM','Domains','Builtin','Aliases','00000220'])
    value=h.node_get_value(alias,'C')
    if not value: raise HiveError('Missing Administrators group record.')
    typ, raw=h.value_value(value); record=bytearray(raw)
    if typ!=3 or len(record)<0x34 or struct.unpack_from('<I',record,0)[0]!=0x220:
        raise HiveError('Unsupported Administrators record.')
    off,length,count=struct.unpack_from('<III',record,0x28); start=0x34+off
    if start+length != len(record) or count>100000:
        raise HiveError('Unsupported Administrators member layout.')
    members=[]; data=record[start:]; pos=0
    for _ in range(count):
        one,pos=_sid(data,pos);members.append(one)
    if pos!=len(data) or members.count(member)!=(0 if add else 1):
        raise HiveError('Administrators membership records disagree.')
    if add: members.append(member)
    else: members.remove(member)
    combined=b''.join(members);record[start:]=combined
    struct.pack_into('<II',record,0x2c,len(combined),len(members))
    h.node_set_value(alias,{'key':'C','t':3,'value':bytes(record)})
    path=['SAM','Domains','Builtin','Aliases','Members']
    parent=_key(h,path);domain_name=_sid_string(base)
    domain_key=h.node_get_child(parent,domain_name)
    if not domain_key:
        if not add: raise HiveError('Missing membership domain index.')
        domain_key=h.node_add_child(parent,domain_name)
    rid_name=f'{rid:08X}';user=h.node_get_child(domain_key,rid_name)
    if not user:
        if not add: raise HiveError('Missing membership user index.')
        user=h.node_add_child(domain_key,rid_name)
        ids=[]
    else:
        default=h.node_get_value(user,'')
        if not default: raise HiveError('Missing membership index value.')
        count, data=h.value_value(default)
        if len(data)!=count*4 or count>100000: raise HiveError('Invalid membership index.')
        ids=list(struct.unpack('<'+'I'*count,data)) if count else []
    if ids.count(0x220)!=(0 if add else 1): raise HiveError('Membership indices disagree.')
    if add: ids.append(0x220)
    else: ids.remove(0x220)
    if not ids:
        h.node_delete_child(user)
    else:
        h.node_set_value(user,{'key':'','t':len(ids),'value':struct.pack('<'+'I'*len(ids),*ids)})
    h.commit(str(output))
    del h
    candidate=Hive(output)
    if (rid in local_administrators(candidate)) != add or candidate.local_users()!=original.local_users():
        raise HiveError('Candidate verification failed.')
    return output
