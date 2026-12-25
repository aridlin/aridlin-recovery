#!/bin/bash
set -euo pipefail
d=$(realpath "$1")
cd "$d"
mode=${2:-uefi}
case $mode in
  uefi) args=(-bios /usr/share/edk2/x64/OVMF.4m.fd);;
  bios) args=();;
  *) exit 2;;
esac
if [[ ${3:-usb} == usb ]]; then
    args+=(-drive file=Aridlin-Recovery-x86_64.iso,format=raw,if=none,id=stick,snapshot=on -device usb-storage,drive=stick,bootindex=1)
else
    args+=(-cdrom Aridlin-Recovery-x86_64.iso -boot d)
fi
exec qemu-system-x86_64 -accel kvm -machine q35 -cpu host -smp 4 -m 4096 -device qemu-xhci -device usb-tablet -vga virtio -display none -serial file:"$mode-boot.log" -monitor unix:"$d/$mode.sock",server=on,wait=off -no-reboot -nic user,model=virtio-net-pci,restrict=on -drive file=demo-ext4.raw,format=raw,if=virtio,snapshot=on -drive file=demo-ntfs.raw,format=raw,if=virtio,snapshot=on "${args[@]}"
