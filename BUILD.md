# Build an Aridlin Recovery USB image

Start from an x86-64 Arch Linux or CachyOS machine. The build downloads signed Arch packages and six Windows installers. It works as a regular user without mounting the host's disks or installing a bootloader on them.

## Build dependencies

Use Python 3.11 or newer, a current Arch keyring and Limine 12. The build expects the Arch locations for the .NET SDK, Mono's .NET Framework 4.7.2 reference assemblies and the Limine boot files. The following packages cover the build tools on a standard Arch installation.

```sh
sudo pacman -S --needed archlinux-keyring bash binutils coreutils cpio curl \
  desktop-file-utils dosfstools dotnet-sdk findutils gawk glib2 gnupg \
  gtk-update-icon-cache kmod libarchive limine mono mtools python python-requests \
  python-yaml shared-mime-info squashfs-tools systemd util-linux xorriso zstd
```

For the optional Kalwer desktop search, install matching versions of Elephant and its desktopapplications plugin on the build host. The image builder only copies them when a Linux Kalwer executable is supplied.

## Build and verify

Allow at least 8 GiB for a fresh build. Use a Linux filesystem that supports symlinks, Unix permissions and executable files. Keep the output directory outside this checkout.

```sh
git clone https://github.com/aridlin/aridlin-recovery.git
cd aridlin-recovery
work=$(mktemp -d)
./build.sh "$work"
(cd "$work" && sha256sum -c Aridlin-Recovery-x86_64.iso.sha256)
printf 'Output directory: %s\n' "$work"
```

Save the ISO and its checksum somewhere permanent before clearing temporary storage. A failed build leaves its staging files for inspection. Use a fresh directory on the next run. Arch is a rolling distribution, so rebuilt images can differ in size, versions and digest.

The build runs the following stages.

1. Compile Recovery.exe and Install.exe. Download the original Windows installers, check their pinned [WinGet records](windows/apps/packages.json), and embed their hashes in the installer picker.
2. Resolve the [Linux packages](tools/packages) against a separate package database. Verify SHA-256 digests and package signatures before extraction.
3. Build the compressed root filesystem and early boot environment. The desktop configuration comes from [overlay](overlay) and the custom Qt application lives in [live](live).
4. Build a Limine hybrid ISO. Append ARIDTOOLS and ARIDLOG on MiB boundaries while preserving the MBR boot code and the EFI partition.
5. Check the partition layout and compare files read back from the finished image with their staged copies. Write the SHA-256 file after verification.

## Optional local programs

These are optional inputs to a new build. Only place files you intend to include on the USB in these directories. Keep profiles, saves and credentials elsewhere. The build ignores the entire payloads directory in Git.

| Path under the checkout | Purpose |
| --- | --- |
| `payloads/gamelinux/rookfall` | Linux Rookfall executable, shortcut R |
| `payloads/kalwerlinux/kalwer` | Linux Kalwer executable, shortcut K |
| `payloads/static/Rookfall/Rookfall.exe` | Portable Windows Rookfall |
| `payloads/static/Kalwer/kalwer.exe` | Portable Windows Kalwer |

Include the accompanying license notices and mark the Linux programs executable. The Windows picker verifies supported versions against [portable.json](windows/apps/portable.json). See the [Rookfall](tools/rookfall.txt) and [Kalwer](tools/kalwer.txt) notes for the versions used in the screenshots. The [installer build notes](windows/apps/BUILD.md) explain how to update the catalog.

## Boot test

With QEMU, KVM, OVMF, ImageMagick and e2fsprogs installed, the helper below uses disposable disk images. Run it immediately after a build, with the same work variable and a fresh output directory. The VM uses snapshots. It does not expose host disks.

```bash
(
  set -e
  set -o noclobber
  : > "$work/demo-ext4.raw"
  : > "$work/demo-ntfs.raw"
  truncate -s 512M "$work/demo-ext4.raw"
  truncate -s 768M "$work/demo-ntfs.raw"
  mkfs.ext4 -q -L ARCHIVE "$work/demo-ext4.raw"
  "$work/root/usr/lib/ld-linux-x86-64.so.2" --library-path "$work/root/usr/lib" \
    "$work/root/usr/bin/mkntfs" -F -Q -L WORKSHOP "$work/demo-ntfs.raw"
)
bash tools/vm.sh "$work" uefi usb &
sleep 25
python3 tools/vmctl.py "$work" uefi snap
python3 tools/vmctl.py "$work" uefi quit
```

Inspect `uefi.png` in the output directory. Substitute `bios` for `uefi` in the VM commands to exercise legacy boot. For a graphical QEMU session, replace `-display none` in [vm.sh](tools/vm.sh) with a display backend supported on your machine.
