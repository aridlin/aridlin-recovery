"""Fixed virtual hardware for offline interactions."""
def system():
    return dict(kernel='6.18.6-arch1-1',firmware='UEFI',cpu='AMD Ryzen 7 7800X3D',threads=16,
        memory=dict(MemTotal=16777216,MemAvailable=13212057),
        gpu=['01:00.0 VGA controller: Radeon RX 7800 XT'],
        usb=['Bus 001 Device 002: ID 0781:5583 Ultra Fit','Bus 002 Device 001: ID 046d:c548 USB Receiver'],
        links={'enp4s0':'up','wlan0':'up'},
        sensors=[dict(name='k10temp / Tctl',current=48.2,critical=89),
                 dict(name='amdgpu / edge',current=39.5,critical=100)],
        batteries=[], disks=[
          dict(name='nvme0n1',type='disk',model='Studio NVMe',size=477<<30,tran='nvme',
               health=dict(passed=True,percentage_used=8,temperature=34,available_spare=100),
               children=[dict(name='nvme0n1p1',type='part',size=256<<20,start=2048,fstype='vfat',parttype='c12a7328-f81f-11d2-ba4b-00a0c93ec93b'),
                         dict(name='nvme0n1p2',type='part',size=16<<20,start=526336,fstype=None),
                         dict(name='nvme0n1p3',type='part',size=476<<30,start=559104,fstype='ntfs')]),
          dict(name='sda',type='disk',model='Studio',size=932<<30,tran='usb',
               health={'passed':True,'197':8,'temperature':37},
               children=[dict(name='sda1',type='part',size=(932<<30)-(1<<20),start=2048,fstype='ntfs')]),
          dict(name='sdb',type='disk',model='Archive',size=2<<40,tran='sata',
               health=dict(passed=True,temperature=32),
               children=[dict(name='sdb1',type='part',size=(2<<40)-(1<<20),start=2048,fstype='ext4')]),
          dict(name='mmcblk0',type='disk',model='Camera',size=64<<30,tran='sd',health={},
               children=[dict(name='mmcblk0p1',type='part',size=(64<<30)-(1<<20),start=2048,fstype='exfat')])])


def rescue_devices():
    sources=[]
    for disk in system()['disks'][:3]:
        sources.append({k:disk[k] for k in ('name','model','size')} | dict(parent=disk['name']))
    return dict(sources=sources,destinations=[dict(name='sdb1',model='Archive',size=2<<40,parent='sdb')])
