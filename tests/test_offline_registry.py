import importlib.util, struct, tempfile, unittest
from pathlib import Path
spec = importlib.util.spec_from_file_location('registry', Path(__file__).parents[1] / 'offline/registry.py')
registry = importlib.util.module_from_spec(spec); spec.loader.exec_module(registry)


def fixture():
    bins = bytearray(4096); bins[:4] = b'hbin'; struct.pack_into('<II', bins, 4, 0, 4096)
    pos = 32
    def cell(data):
        nonlocal pos
        size = (len(data)+4+7)//8*8; offset=pos
        struct.pack_into('<i', bins, pos, -size); bins[pos+4:pos+4+len(data)] = data; pos += size
        return offset
    def node(name, child=None, value=None):
        index = cell(b'li'+struct.pack('<HI', 1, child)) if child is not None else 0xffffffff
        values = cell(struct.pack('<I', value)) if value is not None else 0xffffffff
        raw = name.encode('latin-1'); data = bytearray(76+len(raw)); data[:2]=b'nk'
        struct.pack_into('<H', data, 2, 0x20); struct.pack_into('<I', data, 20, int(child is not None))
        struct.pack_into('<I', data, 28, index); struct.pack_into('<I', data, 36, int(value is not None))
        struct.pack_into('<I', data, 40, values); struct.pack_into('<H', data, 72, len(raw)); data[76:]=raw
        return cell(data)
    vk=bytearray(20);vk[:2]=b'vk';struct.pack_into('<I',vk,12,1001); value=cell(vk)
    child=node('Alice',value=value)
    for name in ('Names','Users','Account','Domains','SAM','ROOT'): child=node(name,child=child)
    struct.pack_into('<i', bins, pos, len(bins)-pos)
    header=bytearray(4096);header[:4]=b'regf';struct.pack_into('<II',header,4,1,1)
    struct.pack_into('<II',header,36,child,4096); check=0
    for i in range(0,508,4): check ^= struct.unpack_from('<I',header,i)[0]
    struct.pack_into('<I',header,508,check)
    return header+bins

class RegistryTests(unittest.TestCase):
    def test_enumeration_and_dirty_refusal(self):
        with tempfile.TemporaryDirectory() as root:
            path=Path(root)/'SAM'; data=fixture(); path.write_bytes(data)
            self.assertEqual(registry.Hive(path).local_users(), [{'name':'Alice','rid':1001}])
            struct.pack_into('<I',data,8,2); path.write_bytes(data)
            with self.assertRaises(registry.HiveError): registry.Hive(path)
    def test_truncated_hive(self):
        with tempfile.TemporaryDirectory() as root:
            path=Path(root)/'SAM';path.write_bytes(b'regf')
            with self.assertRaises(registry.HiveError): registry.Hive(path)

if __name__ == '__main__': unittest.main()
