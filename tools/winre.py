"""Optional, local Windows Recovery payload for the USB's EFI partition.

Use a trusted Windows x64 installation ISO. Only the original boot files and
the single recovery image go on the USB. The installed OS is never accessed.
"""
from pathlib import Path
import struct
import subprocess
import sys
import tempfile


LOADER = 'efi/microsoft/boot/bootmgfw.efi'
MEDIA = ('efi/microsoft/boot', 'boot/boot.sdi', 'bootmgr.efi', 'efi/boot/bootx64.efi')
WIM = 'sources/boot.wim'
INNER = 'Windows/System32/Recovery/Winre.wim'


def check(root):
    for name in (LOADER, 'efi/microsoft/boot/bcd', 'boot/boot.sdi', WIM):
        path = root/name
        if not path.is_file() or not 0 < path.stat().st_size < 2**32:
            raise ValueError(f'Missing or invalid Windows recovery file: {name}')
    with (root/LOADER).open('rb') as f:
        header = f.read(64)
        if header[:2] != b'MZ' or len(header) != 64:
            raise ValueError('Missing Windows x64 EFI header.')
        f.seek(struct.unpack_from('<I', header, 60)[0])
        if f.read(6) != b'PE\x00\x00\x64\x86':
            raise ValueError('Use x64 Windows installation media.')
    with (root/WIM).open('rb') as f:
        header = f.read(124)
        # Winre.wim is a single bootable image, unlike the Setup boot.wim.
        if (len(header) != 124 or header[:8] != b'MSWIM\x00\x00\x00' or
                int.from_bytes(header[44:48], 'little') != 1 or
                int.from_bytes(header[120:124], 'little') != 1):
            raise ValueError('Expected a single bootable Windows RE image.')
    if any((root/'sources'/name).exists() for name in ('install.wim','install.esd')):
        raise ValueError('Do not include the Windows installer on the recovery USB.')


def extract(archive, directory, *entries):
    subprocess.run(['7z', 'x', '-bd', '-ssc-', '-y', '-o'+str(directory),
                    '--', str(archive), *entries], check=True, stdout=subprocess.DEVNULL)
    for path in directory.rglob('*'):
        if path.is_symlink() or not (path.is_dir() or path.is_file()):
            raise ValueError('Unexpected link or special file in Windows media.')


def match(directory, relative):
    current = directory
    for part in Path(relative).parts:
        names = [p for p in current.iterdir() if p.name.casefold() == part.casefold()]
        if len(names) != 1:
            raise ValueError(f'Expected {relative} in Windows x64 media with install.wim.')
        current = names[0]
    return current


def stage(iso, target):
    if not iso.is_file() or iso.suffix.lower() != '.iso':
        raise ValueError('ARID_WINDOWS_ISO must name a local Windows x64 ISO.')
    target.mkdir(exist_ok=True)
    if any(target.iterdir()):
        raise ValueError('Use a clean staging folder without Windows boot files.')
    with tempfile.TemporaryDirectory(dir=target.parent) as temp:
        temp = Path(temp)
        media, payload = temp/'media', temp/'payload'
        extract(iso, media, *MEDIA, 'sources/install.wim')
        installer = match(media, 'sources/install.wim')
        # Multi-index WIMs have numbered directories in 7-Zip. Single-index
        # media may have the Windows directory at the root instead.
        recovery = temp/'recovery'
        extract(installer, recovery, '1/'+INNER, INNER)
        image = match(recovery/'1' if (recovery/'1').is_dir() else recovery, INNER)
        for name in MEDIA:
            # Keep the firmware fallback path exclusive to Limine.
            dest = payload/(LOADER if name == 'efi/boot/bootx64.efi' else name)
            dest.parent.mkdir(parents=True, exist_ok=True)
            match(media, name).rename(dest)
        (payload/WIM).parent.mkdir()
        image.rename(payload/WIM)
        check(payload)
        for item in payload.iterdir():
            item.rename(target/item.name)
    print('Windows Recovery staged for x64 UEFI. Keep this image private.')


def make_esp(work):
    root = work/'winre'
    check(root)
    limine = work/'iso/EFI/BOOT/BOOTX64.EFI'
    image = work/'winre-esp.img'
    size = limine.stat().st_size + sum(p.stat().st_size for p in root.rglob('*') if p.is_file())
    block = 32 * 1024**2
    # Round up and leave room for FAT metadata and directories.
    with image.open('wb') as out:
        out.truncate(max(3, (size + block - 1)//block + 1) * block)
    subprocess.run(['mkfs.fat', '-F', '32', '-n', 'ARIDEFI', image], check=True)
    subprocess.run(['mcopy', '-i', image, '-s', *sorted(root.iterdir()), '::/'], check=True)
    subprocess.run(['mmd', '-i', image, '::/efi/boot'], check=True)
    subprocess.run(['mcopy', '-i', image, limine, '::/efi/boot/bootx64.efi'], check=True)
    subprocess.run(['fsck.fat', '-n', image], check=True)


if __name__ == '__main__':
    try:
        if len(sys.argv) != 3:
            raise ValueError('Usage: winre.py WINDOWS.iso STAGING_DIRECTORY | --esp BUILD_DIRECTORY')
        root = Path(sys.argv[2]).resolve()
        if sys.argv[1] == '--esp':
            make_esp(root)
        else:
            stage(Path(sys.argv[1]).resolve(), root)
    except (ValueError, OSError, subprocess.CalledProcessError) as error:
        raise SystemExit(f'Windows Recovery: {error}')
