"""Append data volumes to an x86 Limine MBR hybrid without moving its EFI image."""
from pathlib import Path
import struct, subprocess as sub, sys, shutil, os
d=Path(sys.argv[1]).resolve()
iso=d/'Aridlin-Recovery-x86_64.iso'
static=d/'static'
dynamic=d/'dynamic'
static.mkdir(exist_ok=True)
dynamic.mkdir(exist_ok=True)
for path in ('Recovery.exe','README.txt'):
    shutil.copyfile(Path('windows')/path,static/path)
for path in Path('windows/shortcuts').glob('*.bat'):
    (static/path.name).write_bytes(path.read_text().replace('\n','\r\n').encode('ascii'))
(dynamic/'START.txt').write_text(
    'ARIDLIN  /  FOLLOW-UP\n\n'
    'Open the dated report here in Windows or read NEXT.txt for the latest check.\n'
    'Only run scripts you requested on a trusted, unmodified USB stick.\n'
    'Nothing runs automatically.\n',
    encoding='ascii', newline='\r\n')
def make(source,label,mb,offset):
    path=d/(label+'.img')
    with path.open('wb') as f: f.truncate(mb*1024*1024)
    sub.run(['mkfs.fat','-F','32','-h',str(offset),'-n',label,str(path)],check=True)
    sub.run(['mcopy','-i',path,'-s',*sorted(source.iterdir()),'::/'],check=True)
    if label=="ARIDTOOLS":
        sub.run(["mattrib","-i",path,"-s","+r","::/*"],check=True)
    sub.run(['fsck.fat','-n',path],check=True)
    return path
def entry(start,count):
    return struct.pack('<B3sB3sII',0,b'\xfe\xff\xff',0x0c,b'\xfe\xff\xff',start,count)
with iso.open('r+b') as out:
    mbr=bytearray(out.read(512))
    assert mbr[510:]==b'\x55\xaa' and mbr[466]==0xef and mbr[446]==128 and mbr[478+4]==0xaf, 'Expected unmodified Limine 12 hybrid MBR'
    assert out.read(8)!=b'EFI PART'
    # Hide the small alignment stub. Keep Limine stage 2, its active flag and ESP.
    mbr[450]=0x83
    mbr[454:462]=mbr[486:494] # protect the entire system area from free-space allocation
    mbr[447:450]=mbr[479:482]
    mbr[451:454]=mbr[483:486]
    payload=sum(f.stat().st_size for f in static.rglob('*') if f.is_file())
    for i,src,label,size in [(2,static,'ARIDTOOLS',max(96,((payload>>20)+49)//32*32)),(3,dynamic,'ARIDLOG',256)]:
        out.seek(0,2)
        start=((out.tell()+1048575)//1048576)*2048
        path=make(src,label,size,start)
        mbr[446+i*16:462+i*16]=entry(start,size*2048)
        out.seek(start*512)
        shutil.copyfileobj(path.open('rb'),out,2**20)
    out.seek(0)
    out.write(mbr)
print(iso,iso.stat().st_size)
