"""Recognize mounted volumes without invoking external tools."""
import os
from pathlib import Path


def medium(device, block_dir=Path('/sys/class/block')):
    """Use the bus, not the partition's name or the removable media flag.

    USB enclosures often advertise their drives as fixed disks. Sysfs links
    both partitions and whole disks to the controller that owns them.
    """
    if not device.startswith('/dev/'):
        return 'disk'
    try:
        name = Path(device).resolve().name
        node = (block_dir / name).resolve(strict=True)
        if any(part.startswith('usb') and part[3:].isdigit() for part in node.parts):
            return 'usb'
        if name.startswith('mmcblk'):
            # The controller may also host embedded eMMC.
            disk = name.split('p', 1)[0]
            if (block_dir / disk / 'device/type').read_text().strip() == 'SD':
                return 'sd'
    except (OSError, RuntimeError):
        pass  # The device may have disappeared while refreshing.
    return 'disk'


def classify(root, device, block_dir=Path('/sys/class/block')):
    kind = medium(os.fsdecode(device), block_dir)
    if root and (Path(root) / 'Windows/System32').is_dir():
        return 'winusb' if kind == 'usb' else 'win'
    return kind
