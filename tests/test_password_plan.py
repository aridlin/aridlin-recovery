import importlib.util, struct, sys, tempfile, unittest
from unittest.mock import patch
from pathlib import Path
sys.path.insert(0, str(Path(__file__).parents[1]))
from offline.password_plan import plan
from offline.account_plan import plan as account_plan
from offline.registry import Hive, HiveError


def fixture(linked=False):
    bins=bytearray(4096);bins[:4]=b'hbin';struct.pack_into('<II',bins,4,0,4096);pos=32
    def cell(data):
        nonlocal pos
        size=(len(data)+11)//8*8;off=pos
        struct.pack_into('<i',bins,pos,-size);bins[pos+4:pos+4+len(data)]=data;pos+=size;return off
    def vk(name, typ, data=None):
        raw=name.encode('latin-1');v=bytearray(20+len(raw));v[:2]=b'vk';struct.pack_into('<H',v,2,len(raw));struct.pack_into('<I',v,12,typ);struct.pack_into('<H',v,16,1);v[20:]=raw
        if data is not None:
            dataoff=cell(data);struct.pack_into('<II',v,4,len(data),dataoff)
        return cell(v)
    def node(name, children=(), values=()):
        index=cell(b'li'+struct.pack('<H',len(children))+b''.join(struct.pack('<I',c) for c in children)) if children else 0xffffffff
        vals=cell(b''.join(struct.pack('<I',v) for v in values)) if values else 0xffffffff
        raw=name.encode('latin-1');d=bytearray(76+len(raw));d[:2]=b'nk';struct.pack_into('<H',d,2,0x20)
        struct.pack_into('<I',d,20,len(children));struct.pack_into('<I',d,28,index);struct.pack_into('<I',d,36,len(values));struct.pack_into('<I',d,40,vals)
        struct.pack_into('<H',d,72,len(raw));d[76:]=raw;return cell(d)
    name=node('Alice',values=[vk('',1001)])
    names=node('Names',children=[name])
    record=bytearray(0xcc+32);struct.pack_into('<II',record,12,0,10);record[0xcc:0xd6]='Alice'.encode('utf-16le')
    struct.pack_into('<II',record,0x9c,12,4);struct.pack_into('<II',record,0xa8,16,8)
    flags=bytearray(0x50);struct.pack_into('<I',flags,0x30,1001);struct.pack_into('<H',flags,0x38,0x10)
    values=[vk('V',3,record),vk('F',3,flags)]
    if linked: values.append(vk('InternetUserName',1,b'test'))
    user=node('000003E9',values=values); users=node('Users',children=[names,user])
    for name in ('Account','Domains','SAM','ROOT'): users=node(name,children=[users])
    struct.pack_into('<i',bins,pos,len(bins)-pos)
    header=bytearray(4096);header[:4]=b'regf';struct.pack_into('<II',header,4,1,1);struct.pack_into('<II',header,36,users,4096)
    checksum=0
    for i in range(0,508,4):checksum^=struct.unpack_from('<I',header,i)[0]
    struct.pack_into('<I',header,508,checksum)
    return bytes(header+bins)

class PlanTests(unittest.TestCase):
    def test_candidate_only_and_wrong_identity(self):
        with tempfile.TemporaryDirectory() as root:
            path=Path(root)/'SAM';original=fixture();path.write_bytes(original)
            result=plan(path,1001,'Alice')
            self.assertEqual(path.read_bytes(),original)
            self.assertEqual(len(result),len(original))
            self.assertEqual(sum(a!=b for a,b in zip(result,original)),2)
            with self.assertRaises(HiveError):plan(path,1001,'Bob')
    def test_enable_disable_plan_does_not_write(self):
        with tempfile.TemporaryDirectory() as root:
            path=Path(root)/'SAM';original=fixture();path.write_bytes(original)
            with patch('offline.account_plan.local_administrators',return_value=set()):
                disabled=account_plan(path,1001,'Alice',False)
            self.assertEqual(path.read_bytes(),original)
            self.assertEqual(sum(a!=b for a,b in zip(disabled,original)),1)
            path.write_bytes(disabled)
            self.assertTrue(Hive(path).account_flags(1001)&1)
            self.assertEqual(account_plan(path,1001,'Alice',True),original)
            with patch('offline.account_plan.local_administrators',return_value=set()):
                with self.assertRaises(HiveError): account_plan(path,1001,'Alice',False)
    def test_refuses_to_disable_last_enabled_admin(self):
        with tempfile.TemporaryDirectory() as root:
            path=Path(root)/'SAM';path.write_bytes(fixture())
            with patch('offline.account_plan.local_administrators',return_value={1001}):
                with self.assertRaises(HiveError): account_plan(path,1001,'Alice',False)
    def test_password_change_refuses_linked_account_marker(self):
        with tempfile.TemporaryDirectory() as root:
            path=Path(root)/'SAM';path.write_bytes(fixture(linked=True))
            with self.assertRaises(HiveError): plan(path,1001,'Alice')
            with self.assertRaises(HiveError): account_plan(path,1001,'Alice',True)

if __name__ == '__main__': unittest.main()
