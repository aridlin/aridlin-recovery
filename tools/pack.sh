#!/bin/bash
set -euo pipefail
d=$(realpath "$1")
iso="$d/iso"
python3 tools/app_packages.py "$d"
# Always stage matching Limine files and BIOS installer, even on a repack.
cp /usr/share/limine/{limine-uefi-cd.bin,limine-bios-cd.bin,limine-bios.sys} "$d/iso/boot/limine/"
cp /usr/share/limine/BOOTX64.EFI "$d/iso/EFI/BOOT/"
cp /usr/share/doc/limine/COPYING "$d/iso/boot/limine/LICENSE"
o="$d/ram/overlay"
if [[ -e "$o" ]]; then mv "$o" "$d/overlay-$(date +%s%N)"; fi
mkdir -p "$o/opt/arid/art" "$o/usr/share/fonts/TTF"
mkdir -p "$o/opt/arid/offline"
cp offline/{registry,groups,integrity,inspection,audit,account_plan,group_plan,backup,backup_space,apps,transaction,operations,write_session}.py "$o/opt/arid/offline/"
cp -r overlay/. "$o/"
cp live/*.py live/press.lua live/globe*.bin windows/Prepare-NTFS.bat "$o/opt/arid/"
if [[ -d "$d/gamelinux" ]]; then mkdir -p "$iso/Rookfall"; cp -r "$d/gamelinux/." "$iso/Rookfall/"; fi
if [[ -x "$d/kalwerlinux/kalwer" ]]; then
    mkdir -p "$iso/Kalwer"
    cp -r "$d/kalwerlinux/." "$iso/Kalwer/"
else
    sed -i '/^hl.bind("ALT + Space"/d' "$o/home/live/.config/hypr/hyprland.lua"
fi
sha256sum "$iso/boot/arid.sfs" | cut -d" " -f1 > "$o/opt/arid/system.sha256"
cp art/*.png art/*.svg art/*.txt "$o/opt/arid/art/"
cp art/*.ttf "$o/usr/share/fonts/TTF/"
cp art/press_ground.png "$iso/boot/press.png"
cp boot/limine.conf "$iso/limine.conf"
boot=(-b boot/limine/limine-bios-cd.bin -no-emul-boot -boot-load-size 4 -boot-info-table
      --efi-boot boot/limine/limine-uefi-cd.bin -efi-boot-part --efi-boot-image)
if [[ -d "$d/winre" ]]; then
    # Give Windows a real disk partition. Firmware that probes El Torito
    # first can otherwise hide the FAT filesystem containing the BCD.
    python3 -B tools/winre.py --esp "$d"
    boot=(-efi-boot-part "$d/winre-esp.img")
    cat boot/winre.conf >> "$iso/limine.conf"
fi
install -m 755 boot/init "$d/ram/init"
if [[ -f windows/Recovery.exe ]]; then
    mkdir -p "$iso/Windows"
    cp windows/Recovery.exe "$iso/Windows/"
    if [[ -f windows/README.txt ]]; then cp windows/README.txt "$iso/Windows/"; fi
fi
(cd "$d/ram"; find . -print0 | cpio --quiet --null -o -H newc --owner 0:0 | zstd -q -T4 -6 -o "$iso/boot/live.img" -f)
xorriso -as mkisofs -quiet -o "$d/Aridlin-Recovery-x86_64.iso" -V ARIDREC -R -r -J \
    -hfsplus -apm-block-size 2048 "${boot[@]}" --protective-msdos-label "$iso"
limine bios-install "$d/Aridlin-Recovery-x86_64.iso"
ls -lh "$d/Aridlin-Recovery-x86_64.iso"
python3 tools/volumes.py "$d"
