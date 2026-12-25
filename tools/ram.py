from pathlib import Path
import subprocess as sp, shutil, re, sys, os
d=Path(sys.argv[1]).resolve()
r=d/'root'
b=d/'ram'
for x in 'bin lib lib/modules dev proc sys run tmp new etc'.split():
    (b/x).mkdir(parents=True,exist_ok=True)
if not (b/'lib64').exists(): (b/'lib64').symlink_to('lib')
def elf(path,dest):
    if dest.exists(): return
    shutil.copy2(path,dest)
    deps=sp.check_output(['readelf','-d',path],text=True)
    for lib in re.findall(r'NEEDED.*?\[(.*?)\]',deps):
        elf(r/'usr/lib'/lib,b/'lib'/lib)
for exe in ['mount','switch_root','blkid','kmod','../lib/initcpio/busybox']:
    elf(r/'usr/bin'/exe,b/'bin'/Path(exe).name)
elf(r/'usr/lib/ld-linux-x86-64.so.2',b/'lib/ld-linux-x86-64.so.2')
for name in 'sh cp mkdir seq sleep umount cat chmod chown ls'.split()+['modprobe']:
    dst=b/'bin'/name
    if not dst.exists(): dst.symlink_to('kmod' if name=='modprobe' else 'busybox')
k=next((r/'usr/lib/modules').iterdir()).name
m=b/'lib/modules'/k
m.mkdir(exist_ok=True)
for path in (r/'usr/lib/modules'/k).glob('modules.builtin*'):
    shutil.copy2(path,m)
for name in 'loop squashfs overlay isofs nls_utf8 sr_mod sd_mod virtio_pci virtio_blk virtio_scsi ata_piix ahci nvme xhci_pci xhci_hcd ehci_pci ohci_pci uhci_hcd usb_storage uas sdhci_pci mmc_block'.split():
    for line in sp.check_output(['modprobe','-d',r,'-S',k,'--show-depends',name],text=True).splitlines():
        if line.startswith('insmod '):
            src=Path(line.split()[1])
            dest=b/src.relative_to(r)
            dest.parent.mkdir(parents=True,exist_ok=True)
            shutil.copy2(src,dest)
(b/'lib/modules'/k/'modules.order').touch()
sp.run(['depmod','-b',b,k],check=True)
(b/'usr').mkdir(exist_ok=True)
for path,target in [('usr/lib','../lib'),('usr/bin','../bin'),('sbin','bin')]:
    if not (b/path).exists(): (b/path).symlink_to(target)
