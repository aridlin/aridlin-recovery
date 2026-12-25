import struct, unittest
from offline.groups import local_administrators
from offline.registry import Hive, HiveError


def sid(*parts):
    return bytes([1,len(parts)])+b'\0\0\0\0\0\x05'+struct.pack('<'+'I'*len(parts),*parts)


class FakeHive:
    u32=staticmethod(Hive.u32)
    def __init__(self):
        base=sid(21,111,222,333)
        account=bytearray(0x40+len(base));struct.pack_into('<I',account,0x38,0);account[0x40:]=base
        members=sid(21,111,222,333,1001)+sid(21,999,888,777,1001)
        alias=bytearray(0x34+len(members));struct.pack_into('<I',alias,0,0x220)
        struct.pack_into('<III',alias,0x28,0,len(members),2);alias[0x34:]=members
        self.data=bytes(account+alias);self.spans={'account':(0,len(account)),'alias':(len(account),len(alias))}
    def path(self, parts): return 'alias' if parts[-1]=='00000220' else 'account'
    def value_span(self, key, name): return self.spans[key]

class GroupTests(unittest.TestCase):
    def test_only_local_domain_members_match(self):
        self.assertEqual(local_administrators(FakeHive()),{1001})
    def test_truncated_members_rejected(self):
        hive=FakeHive();hive.data=hive.data[:-1]
        with self.assertRaises(HiveError):local_administrators(hive)

if __name__ == '__main__': unittest.main()
