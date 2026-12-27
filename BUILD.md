# Build an Aridlin Recovery USB image

Start from an x86-64 Arch Linux or CachyOS machine. The build downloads signed Arch packages and six Windows installers plus four portable ZIPs. It works as a regular user without mounting the host's disks or installing a bootloader on them.

## Build dependencies

Use Python 3.11 or newer, a current Arch keyring and Limine 12. The build expects the Arch locations for the .NET SDK, Mono's .NET Framework 4.7.2 reference assemblies and the Limine boot files. The following packages cover the build tools on a standard Arch installation.

```sh
sudo pacman -S --needed archlinux-keyring bash binutils coreutils cpio curl \
  desktop-file-utils dosfstools dotnet-sdk findutils gawk git glib2 gnupg \
  gtk-update-icon-cache kmod libarchive limine mono mtools python python-requests \
  python-yaml shared-mime-info squashfs-tools systemd util-linux xorriso zstd
```

For the two-line Powerlevel10k theme, install the `zsh-theme-powerlevel10k` package on the build host. The builder copies its packaged scripts, status daemon and licenses. When absent, the live Zsh profile uses its native prompt.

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
3. Fetch the pinned [Neovim plugin trees](editor/plugins.lock), stage runtime files and licenses, then build the compressed root filesystem and early boot environment. The desktop configuration comes from [overlay](overlay) and the custom Qt application lives in [live](live).
4. Fetch and check the four x64 vendor ZIPs from [the offline catalog](live/appcatalog.py), then include them under `Offline/` on the ISO filesystem. The live helper verifies them again before copying files. Build a Limine hybrid ISO. Append ARIDTOOLS and ARIDLOG on MiB boundaries while preserving the MBR boot code and the EFI partition.
5. Check the partition layout and compare files read back from the finished image with their staged copies. Write the SHA-256 file after verification.

## Private Windows Recovery USB

Install the `7zip` package and supply a trusted local x64 Windows ISO containing `sources/install.wim`. Allow another 12 GiB of working space for extraction and packaging. This build uses the [Windows RE image inside the first Windows image](https://learn.microsoft.com/windows-hardware/manufacture/desktop/add-update-to-winre?view=windows-11). Media with only `install.esd` or split WIM files are unsupported.

```sh
work=$(mktemp -d)
ARID_WINDOWS_ISO=/path/to/Windows-x64.iso ./build.sh "$work"
(cd "$work" && sha256sum -c Aridlin-Recovery-x86_64.iso.sha256)
```

Keep the resulting ISO and build directory private. The optional build places the Windows loader, BCD, boot files and WinRE on the USB EFI partition alongside Limine. It excludes the full Windows installer. Verification reads the EFI files back from the final image. The normal build requires no Windows media.

Use the writer with a 4 GB or larger USB and boot in x64 UEFI mode for WinRE. The WinRE build omits optical boot entries so firmware sees the disk partitions. For QEMU, attach the image as a raw USB disk and use private, writable OVMF variables for the one-time restart test. Choose **Windows Recovery** manually if firmware variables are unavailable.

## Editor, shell and writers

Default builds fetch the 47 redistributable plugin revisions from their upstream repositories. For an offline editor build, set `ARID_EDITOR_PLUGINS` to an existing directory of matching Git checkouts before running the build. The image never imports your home directory, private shell files, clipboard, swap or editor history. The [live profile](shell/) and [editor setup](editor/) are maintained in this tree.

With local checkouts only, `ARID_PERSONAL_THEMES=1` also stages the two personal themes. Keep that image private. To test the packaged editor with local Neovim after a build, run `python3 editor/smoke.py "$work/root"`.

Build the writers separately. The Windows build uses Mono and the Linux package uses PyQt6. The test scripts use temporary files.

```sh
bash burner/linux/package.sh "$work"
bash burner/windows/build.sh
bash burner/windows/test.sh "$work/Aridlin-Recovery-x86_64.iso"
python3 -m unittest discover -s burner/linux
python3 -m unittest discover -s tests
```

The [Dither Press kit](https://github.com/aridlin/dither-press) has its own checkout and tests. To compare the shared controls with a local clone, run `python3 tools/export-style.py /path/to/dither-press --check`. Omit `--check` to copy Recovery’s shared components into that clone.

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
