"""Check the bytes of a finished raw hybrid image, including its non-ISO partitions."""
from pathlib import Path
import sys,hashlib,subprocess as sp,struct,io
d=Path(sys.argv[1]).resolve(); iso=d/'Aridlin-Recovery-x86_64.iso'
def digest(path):
    with path.open('rb') as f: return hashlib.file_digest(f,'sha256').hexdigest()
with iso.open('rb') as f:
    mbr=f.read(512)
    parts=[struct.unpack_from('<B3sB3sII',mbr,446+16*i) for i in range(4)]
    assert mbr[510:]==b'\x55\xaa' and [e[2] for e in parts]==[0x83,0xef,0xc,0xc]
    previous=0
    for p in sorted(parts,key=lambda p:p[4]):
        assert p[4]>=previous
        previous=p[4]+p[5]
    assert previous*512==iso.stat().st_size
    for folder,p in [('static',parts[2]),('dynamic',parts[3])]:
        offset=p[4]*512
        f.seek(offset+82)
        assert f.read(8)==b'FAT32   '
        files=[x for x in (d/folder).rglob('*') if x.is_file()]
        for x in files:
            cmd=['mtype','-i',str(iso)+'@@'+str(offset),'::/'+str(x.relative_to(d/folder))]
            assert hashlib.sha256(sp.check_output(cmd)).hexdigest()==digest(x),x
        print(folder,len(files),'FAT32 files verified')
required=['boot/arid.sfs','boot/vmlinuz','boot/live.img','Windows/Recovery.exe','EFI/BOOT/BOOTX64.EFI']
for path in ['Rookfall/rookfall', 'Kalwer/kalwer']:
    if (d/'iso'/path).is_file():
        required.append(path)
for path in required:
    with sp.Popen(['bsdtar','-xOf',iso,path],stdout=sp.PIPE) as proc:
        assert hashlib.file_digest(proc.stdout,'sha256').hexdigest()==digest(d/'iso'/path),path
        assert proc.wait()==0
    print(path,'verified')
assert not (d/'ram/overlay/opt/debug.sh').exists()
assert not list((d/'ram').rglob('*.key'))
assert not list((d/'ram').rglob('debug.service'))
assert not list((d/'root/etc/ssh').glob('ssh_host*'))
sha=digest(iso)
(d/(iso.name+'.sha256')).write_text(sha+'  '+iso.name+'\n')
print(sha,iso.stat().st_size)
