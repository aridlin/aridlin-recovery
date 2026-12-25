"""Check the bytes of a finished raw hybrid image, including its non-ISO partitions."""
from pathlib import Path
import sys,hashlib,subprocess as sp,struct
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
    winre = (d/'winre').is_dir()
    volumes = [('static',parts[2]),('dynamic',parts[3])]
    if winre:
        volumes.append(('winre',parts[1]))
    for folder,p in volumes:
        offset=p[4]*512
        f.seek(offset+82)
        assert f.read(8)==b'FAT32   '
        files={str(x.relative_to(d/folder)):x for x in (d/folder).rglob('*') if x.is_file()}
        if folder == 'winre':
            files['efi/boot/bootx64.efi'] = d/'iso/EFI/BOOT/BOOTX64.EFI'
        for name,x in files.items():
            cmd=['mtype','-i',str(iso)+'@@'+str(offset),'::/'+name]
            with sp.Popen(cmd,stdout=sp.PIPE) as proc:
                assert hashlib.file_digest(proc.stdout,'sha256').hexdigest()==digest(x),x
                assert proc.wait()==0,x
        print(folder,len(files),'FAT32 files verified')
required=['boot/arid.sfs','boot/vmlinuz','boot/live.img','limine.conf','Windows/Recovery.exe','EFI/BOOT/BOOTX64.EFI']
assert ('/Windows Recovery\n' in (d/'iso/limine.conf').read_text()) == winre
assert (d/'static/HID.bat').is_file()
if winre:
    from winre import check, LOADER
    check(d/'winre')
    assert 'path: boot(2):/'+LOADER in (d/'iso/limine.conf').read_text()
    with iso.open('rb') as f:
        f.seek(16*2048)
        assert b'EL TORITO SPECIFICATION' not in f.read(16*2048)
    print('Windows Recovery x64 USB files and UEFI menu verified')
for path in ['Rookfall/rookfall', 'Kalwer/kalwer']:
    if (d/'iso'/path).is_file():
        required.append(path)
for path in required:
    with sp.Popen(['bsdtar','-xOf',iso,path],stdout=sp.PIPE) as proc:
        assert hashlib.file_digest(proc.stdout,'sha256').hexdigest()==digest(d/'iso'/path),path
        assert proc.wait()==0
    print(path,'verified')
from app_packages import APPS
for app in APPS:
    if app.url:
        with sp.Popen(['bsdtar','-xOf',iso,'Offline/'+app.archive],stdout=sp.PIPE) as proc:
            assert hashlib.file_digest(proc.stdout,'sha256').hexdigest()==app.sha256
            assert proc.wait()==0
        print(app.archive,'verified')
root=d/'root'
for required_config in ['usr/share/ghostty/shell-integration/zsh/.zshenv',
                        'usr/share/zsh/plugins/zsh-syntax-highlighting/.version',
                        'usr/share/zsh/plugins/zsh-syntax-highlighting/.revision-hash']:
    assert (root/required_config).is_file()
    assert sp.check_output(['unsquashfs','-cat',d/'iso/boot/arid.sfs',required_config])==(root/required_config).read_bytes()
bundle=root/'opt/arid-editor'
plugins=(bundle/'plugins.lock').read_text().splitlines()
assert len(plugins) in (47,49)
assert all((bundle/'plugins'/entry.split()[0]).is_dir() for entry in plugins)
assert not list(bundle.rglob('.git'))
assert not list(bundle.rglob('*.key'))
assert all((root/'usr/bin'/binary).is_file() for binary in ['ghostty','zsh','nvim','foot','xterm'])
home=d/'ram/overlay/home/live'
assert (home/'.zshrc').is_file() and (home/'.config/ghostty/press-warp.glsl').is_file()
assert not any((home/name).exists() for name in ['.ssh','.zsh_history','.bash_history','.local','.cache'])
assert not (d/'dynamic/Prepare-NTFS.bat').exists()
print(len(plugins),'offline editor plugins, terminal and initial dynamic volume verified')
assert not (d/'ram/overlay/opt/debug.sh').exists()
assert not list((d/'ram').rglob('*.key'))
assert not list((d/'ram').rglob('debug.service'))
assert not list((d/'root/etc/ssh').glob('ssh_host*'))
sha=digest(iso)
(d/(iso.name+'.sha256')).write_text(sha+'  '+iso.name+'\n')
print(sha,iso.stat().st_size)
