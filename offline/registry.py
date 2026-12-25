"""Bounded, read-only Windows REGF reader for local account enumeration.

The reader rejects dirty hives instead of attempting transaction-log replay.
Reference: msuhanov/regf, Windows registry file format specification.
"""
import struct
import os
import stat
from pathlib import Path


class HiveError(ValueError):
    pass


class Hive:
    def __init__(self, path):
        path = Path(path)
        fd = os.open(path, os.O_RDONLY | os.O_NOFOLLOW)
        with os.fdopen(fd, 'rb') as source:
            info = os.fstat(source.fileno())
            if not stat.S_ISREG(info.st_mode) or info.st_size > 128 * 1024 * 1024:
                raise HiveError('Hive is not a supported regular file.')
            self.data = source.read(128 * 1024 * 1024 + 1)
            if len(self.data) != info.st_size:
                raise HiveError('Hive changed while being read.')
        if len(self.data) < 8192 or self.data[:4] != b'regf':
            raise HiveError('Not a REGF hive.')
        if self.u32(self.data, 4) != self.u32(self.data, 8):
            raise HiveError('Dirty hive: transaction log replay is required.')
        checksum = 0
        for i in range(0, 508, 4): checksum ^= self.u32(self.data, i)
        if checksum == 0xffffffff: checksum = 0xfffffffe
        if checksum == 0: checksum = 1
        if checksum != self.u32(self.data, 508):
            raise HiveError('Hive header checksum mismatch.')
        length = self.u32(self.data, 40)
        if length == 0 or length % 4096 or length > len(self.data) - 4096:
            raise HiveError('Invalid hive bins length.')
        self.end = 4096 + length
        self.allocated = set()
        pos = 4096
        while pos < self.end:
            if self.data[pos:pos+4] != b'hbin' or self.u32(self.data, pos+4) != pos-4096:
                raise HiveError('Invalid hive bin header.')
            size = self.u32(self.data, pos+8)
            if size < 4096 or size % 4096 or pos+size > self.end:
                raise HiveError('Invalid hive bin size.')
            cellpos = pos + 32
            while cellpos < pos + size:
                if cellpos + 4 > pos + size:
                    raise HiveError('Truncated cell header.')
                cellsize = struct.unpack_from('<i', self.data, cellpos)[0]
                if cellsize == 0 or abs(cellsize) < 8 or abs(cellsize) % 8 or cellpos + abs(cellsize) > pos + size:
                    raise HiveError('Invalid cell boundary.')
                if cellsize < 0: self.allocated.add(cellpos - 4096)
                cellpos += abs(cellsize)
            pos += size
        self.root = self.u32(self.data, 36)
        self.key(self.root)

    @staticmethod
    def u32(data, offset):
        if offset < 0 or offset + 4 > len(data): raise HiveError('Truncated registry structure.')
        return struct.unpack_from('<I', data, offset)[0]

    @staticmethod
    def u16(data, offset):
        if offset < 0 or offset + 2 > len(data): raise HiveError('Truncated registry structure.')
        return struct.unpack_from('<H', data, offset)[0]

    def cell(self, offset):
        pos = 4096 + offset
        if offset not in self.allocated or pos < 4096 or pos + 4 > self.end or offset % 8:
            raise HiveError('Invalid cell offset.')
        size = struct.unpack_from('<i', self.data, pos)[0]
        if size >= -4 or (-size) % 8 or pos-size > self.end:
            raise HiveError('Invalid or unallocated registry cell.')
        return self.data[pos+4:pos-size]

    def key(self, offset):
        data = self.cell(offset)
        if len(data) < 76 or data[:2] != b'nk': raise HiveError('Invalid key node.')
        length = self.u16(data, 72)
        if 76+length > len(data): raise HiveError('Truncated key name.')
        raw = data[76:76+length]
        try: name = raw.decode('latin-1' if self.u16(data, 2) & 0x20 else 'utf-16le')
        except UnicodeError as exc: raise HiveError('Invalid key name.') from exc
        return name, data

    def _index(self, offset, depth=0):
        if depth > 1: raise HiveError('Invalid nested subkey index.')
        data = self.cell(offset)
        if len(data) < 4: raise HiveError('Invalid subkey index.')
        sig = data[:2]; count = self.u16(data, 2)
        if sig not in (b'li', b'lf', b'lh', b'ri'): raise HiveError('Unknown subkey index.')
        stride = 8 if sig in (b'lf', b'lh') else 4
        if 4 + count*stride > len(data): raise HiveError('Truncated subkey index.')
        for i in range(count):
            item = self.u32(data, 4+i*stride)
            if sig == b'ri': yield from self._index(item, depth+1)
            else: yield item

    def children(self, key):
        _, data = self.key(key)
        count = self.u32(data, 20)
        if count == 0: return []
        if count > 100000: raise HiveError('Too many subkeys.')
        offsets = list(self._index(self.u32(data, 28)))
        if len(offsets) != count: raise HiveError('Subkey count mismatch.')
        return [(self.key(offset)[0], offset) for offset in offsets]

    def path(self, parts):
        key = self.root
        for part in parts:
            matches = [offset for name, offset in self.children(key) if name.casefold() == part.casefold()]
            if len(matches) != 1: raise HiveError('Registry key not found or ambiguous: '+part)
            key = matches[0]
        return key

    def values(self, key):
        _, node = self.key(key)
        count = self.u32(node, 36)
        if count == 0: return []
        if count > 100000: raise HiveError('Too many values.')
        items = self.cell(self.u32(node, 40))
        if count*4 > len(items): raise HiveError('Truncated value list.')
        result = []
        for i in range(count):
            v = self.cell(self.u32(items, i*4))
            if len(v) < 20 or v[:2] != b'vk': raise HiveError('Invalid value node.')
            n = self.u16(v, 2)
            if 20+n > len(v): raise HiveError('Truncated value name.')
            try: name = v[20:20+n].decode('latin-1' if self.u16(v, 16)&1 else 'utf-16le')
            except UnicodeError as exc: raise HiveError('Invalid value name.') from exc
            result.append((name, self.u32(v, 12)))
        return result

    def value_span(self, key, wanted):
        """Return a bounded value-data offset and size; never follows big-data lists."""
        _, node = self.key(key)
        count = self.u32(node, 36)
        if count > 100000: raise HiveError('Too many values.')
        if not count: raise HiveError('Value not found.')
        items = self.cell(self.u32(node, 40))
        if count * 4 > len(items): raise HiveError('Truncated value list.')
        matches = []
        for i in range(count):
            v = self.cell(self.u32(items, i*4))
            if len(v) < 20 or v[:2] != b'vk': raise HiveError('Invalid value node.')
            n = self.u16(v, 2)
            if 20+n > len(v): raise HiveError('Truncated value name.')
            try: name = v[20:20+n].decode('latin-1' if self.u16(v, 16)&1 else 'utf-16le')
            except UnicodeError as exc: raise HiveError('Invalid value name.') from exc
            if name.casefold() == wanted.casefold(): matches.append(v)
        if len(matches) != 1: raise HiveError('Value not found or ambiguous.')
        v = matches[0]; size = self.u32(v, 4)
        if self.u32(v, 12) != 3 or size & 0x80000000 or size > 16344:
            raise HiveError('Unsupported value type or layout.')
        offset = self.u32(v, 8); data = self.cell(offset)
        if len(data) < size: raise HiveError('Truncated value data.')
        return 4096 + offset + 4, size

    def local_users(self):
        names = self.path(['SAM', 'Domains', 'Account', 'Users', 'Names'])
        result = []
        seen_names = set(); seen_rids = set()
        for name, key in self.children(names):
            default = [kind for value, kind in self.values(key) if value == '']
            if len(default) != 1: raise HiveError('Invalid user RID record.')
            if name.casefold() in seen_names or default[0] in seen_rids:
                raise HiveError('Duplicate local account identity.')
            seen_names.add(name.casefold()); seen_rids.add(default[0])
            result.append({'name': name, 'rid': default[0]})
        return sorted(result, key=lambda x: (x['name'].casefold(), x['rid']))

    def account_flags(self, rid):
        if not isinstance(rid, int) or not 0 < rid <= 0xffffffff:
            raise HiveError('Invalid account identifier.')
        key = self.path(['SAM','Domains','Account','Users',f'{rid:08X}'])
        offset, size = self.value_span(key, 'F')
        data = self.data[offset:offset+size]
        if len(data) < 0x50 or self.u32(data, 0x30) != rid:
            raise HiveError('Unsupported local account record.')
        return self.u16(data, 0x38)

    def has_online_markers(self, rid):
        key = self.path(['SAM','Domains','Account','Users',f'{rid:08X}'])
        names = {name.casefold() for name, _ in self.values(key)}
        return bool(names & {'internetusername','internetuid','internetprovidername'})
