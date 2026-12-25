#!/bin/bash
set -euo pipefail
d=$(realpath "$1")
r=$d/root
k=$(basename "$r"/usr/lib/modules/*)
mkdir -p "$r/etc/systemd/system"
systemd-hwdb --root="$r" update --usr
ln -sfn /usr/lib/systemd/system/NetworkManager-dispatcher.service "$r/etc/systemd/system/dbus-org.freedesktop.nm-dispatcher.service"
depmod -b "$r" "$k"
mkdir -p "$d/iso/boot/limine" "$d/iso/EFI/BOOT" "$r"/{etc/{systemd/system,udev/rules.d,tmpfiles.d},home/{live,relay}}
cp "$r/usr/lib/modules/$k/vmlinuz" "$d/iso/boot/vmlinuz"
cp /usr/share/limine/{limine-uefi-cd.bin,limine-bios-cd.bin,limine-bios.sys} "$d/iso/boot/limine/"
cp /usr/share/limine/BOOTX64.EFI "$d/iso/EFI/BOOT/"
cp /usr/share/doc/limine/COPYING "$d/iso/boot/limine/LICENSE"
awk '{print $NF,$3}' "$d/targets" | sed -E 's|^.+/||' > "$d/iso/packages.txt"
if [[ -f "$r/usr/share/zsh-theme-powerlevel10k/powerlevel10k.zsh-theme" ]]; then pacman -Q zsh-theme-powerlevel10k >> "$d/iso/packages.txt"; fi
cd "$r"
if [[ -x "$d/kalwerlinux/kalwer" && -x /usr/bin/elephant && -f /usr/lib/elephant/desktopapplications.so ]]; then
    install -D -m755 /usr/bin/elephant usr/bin/elephant
    install -D -m755 /usr/lib/elephant/desktopapplications.so usr/lib/elephant/desktopapplications.so
    for p in elephant elephant-desktopapplications; do install -D -m644 "/usr/share/licenses/$p/LICENSE" "usr/share/licenses/$p/LICENSE"; done
    pacman -Q elephant elephant-desktopapplications >> "$d/iso/packages.txt"
fi
glib-compile-schemas usr/share/glib-2.0/schemas
XDG_DATA_DIRS="$r/usr/share" update-mime-database usr/share/mime
gtk-update-icon-cache -fq -t usr/share/icons/Adwaita
update-desktop-database usr/share/applications
for user in live relay; do
    uid=1000
    if [[ $user == relay ]]; then uid=1001; fi
    grep -q "^$user:" etc/passwd || echo "$user:x:$uid:$uid:Recovery:/home/$user:/usr/bin/bash" >> etc/passwd
    grep -q "^$user:" etc/group || echo "$user:x:$uid:" >> etc/group
    grep -q "^$user:" etc/shadow || echo "$user:*:19800::::::" >> etc/shadow
done
echo 'arid-recovery' > etc/hostname
echo 'LANG=C.UTF-8' > etc/locale.conf
echo '127.0.0.1 localhost arid-recovery' > etc/hosts
echo '::1 localhost' >> etc/hosts
echo 'd /home/live 0700 live live -' > etc/tmpfiles.d/arid.conf
echo 'd /home/relay 0700 relay relay -' >> etc/tmpfiles.d/arid.conf
ln -sfn /usr/share/zoneinfo/Europe/Warsaw etc/localtime
for rule in 64-md-raid-assembly.rules 69-dm-lvm.rules; do ln -sfn /dev/null "etc/udev/rules.d/$rule"; done
mkdir -p etc/systemd/system/{getty.target.wants,multi-user.target.wants,getty@tty1.service.d} etc/systemd/system-generators
ln -sfn /dev/null etc/systemd/system-generators/systemd-ssh-generator
ln -sfn /usr/lib/systemd/system/getty@.service etc/systemd/system/getty.target.wants/getty@tty1.service
ln -sfn /usr/lib/systemd/system/NetworkManager.service etc/systemd/system/multi-user.target.wants/NetworkManager.service
cat > etc/systemd/system/getty@tty1.service.d/boot.conf <<'UNIT'
[Service]
ExecStart=
ExecStart=-/usr/bin/agetty --autologin live --noclear - linux
RestartSec=2
UNIT
chmod u+r usr/lib/dbus-daemon-launch-helper
chmod 4755 usr/bin/pkexec usr/lib/polkit-1/polkit-agent-helper-1 usr/lib/Xorg.wrap
cat > "$d/excludes" <<'LIST'
usr/share/locale
usr/share/gir-1.0
usr/share/hypr/wall*
usr/share/hypr/lockdead*
usr/share/qt6/translations
usr/lib/cmake
usr/lib/modules/*/vmlinuz
usr/lib/firmware/nvidia/*/gsp/gsp-535.*
usr/lib/firmware/intel/ipu*
usr/lib/firmware/intel/vsc
usr/lib/firmware/intel/ish
usr/lib/firmware/intel/ibt-*
usr/lib/firmware/intel/avs
usr/lib/firmware/intel/vpu
usr/lib/*.a
usr/lib/qt6/*.a
usr/lib/pkgconfig
usr/share/pkgconfig
usr/lib/modules/*/kernel/drivers/media
usr/lib/modules/*/kernel/drivers/staging/media
usr/lib/modules/*/kernel/drivers/infiniband
usr/lib/modules/*/kernel/net/bluetooth
usr/lib/modules/*/kernel/drivers/bluetooth
usr/lib/modules/*/kernel/drivers/isdn
usr/lib/modules/*/kernel/drivers/usb/serial
LIST
mksquashfs "$r" "$d/iso/boot/arid.sfs" -noappend -no-progress -no-xattrs -all-root -comp zstd -Xcompression-level 16 -b 256K -processors 8 -wildcards -ef "$d/excludes"
