"""One-time restart into Windows Recovery on this live USB, never an internal BCD edit."""
from pathlib import Path
import re
import subprocess

ENTRY = 'Windows-Recovery'
FIRMWARE = Path('/sys/firmware/efi')
LOADER_GUID = '4a67b082-0a4c-41cf-b6c7-440b29bb8c4f'


def available(runtime, firmware=FIRMWARE):
    if not firmware.is_dir():
        return False
    try:
        boot = (runtime/'device').read_text().strip()
        menu = (runtime/'disc/limine.conf').read_text().splitlines()
    except (OSError, UnicodeError):
        return False
    return bool(re.fullmatch(r'/dev/(?:sd[a-z]+|vd[a-z]+|nvme\d+n\d+|mmcblk\d+)', boot)
                and '/Windows Recovery' in menu)


def entries(path):
    # The Linux efivarfs header precedes the Boot Loader Interface's UTF-16 list.
    return path.read_bytes()[4:].decode('utf-16-le').split('\0')


def restart(runtime, run, firmware=FIRMWARE):
    if not available(runtime, firmware):
        raise ValueError('Boot the Windows Recovery edition from a raw USB in UEFI mode.')
    disk = (runtime/'device').read_text().strip()
    part = disk + ('p' if disk[-1].isdigit() else '') + '2'
    if run('lsblk', '-dno', 'LABEL', part) != 'ARIDEFI':
        raise ValueError('Reconnect the recovery USB and try again.')
    variables = firmware/'efivars'
    choices = variables/('LoaderEntries-'+LOADER_GUID)
    once = variables/('LoaderEntryOneShot-'+LOADER_GUID)
    manual = 'Restart from the USB and choose Windows Recovery in the boot menu.'
    try:
        supported = ENTRY in entries(choices)
    except (OSError, UnicodeError):
        supported = False
    if not supported:
        raise ValueError('One-time selection is unavailable. '+manual)
    if once.exists():
        raise ValueError('A one-time boot selection is already set. '+manual)

    # Limine publishes LoaderEntries even when logind has no mounted ESP to
    # enumerate. bootctl writes just the one-shot selection, never BootOrder.
    try:
        run('bootctl', 'set-oneshot', ENTRY)
        if entries(once)[0] != ENTRY:
            raise OSError('Could not verify the next boot selection.')
        run('systemctl', 'reboot')
    except (OSError, ValueError, subprocess.SubprocessError) as error:
        try:
            if once.exists() and entries(once)[0] == ENTRY:
                run('bootctl', 'set-oneshot', '')
        except (OSError, ValueError, subprocess.SubprocessError):
            raise ValueError('Restart failed. The one-time selection may still be set. '+manual) from error
        raise ValueError('Could not schedule Windows Recovery. '+manual) from error
