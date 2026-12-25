# Aridlin Recovery

Boot a PC from USB, check a drive, copy files and carry the results back into Windows. Aridlin Recovery pairs a live Arch Linux desktop with two FAT32 volumes that Windows can read.

[Build the ISO](BUILD.md) · [Windows companion](windows/README.txt) · [Offline installer catalog](windows/apps/packages.json)

![Aridlin Recovery running in a UEFI virtual machine](docs/desktop.png)

The native Qt console runs in Hyprland. The Earth rotates using locally stored coastline data. The desktop works offline and includes a basic graphics option for machines that need software rendering.

## Make a recovery stick

This repository contains the source and build scripts. The [build guide](BUILD.md) covers dependencies, optional programs and VM testing. With the dependencies installed on x86-64 Arch Linux or CachyOS, run these commands from the checkout.

```bash
work=$(mktemp -d)
./build.sh "$work"
(cd "$work" && sha256sum -c Aridlin-Recovery-x86_64.iso.sha256)
```

**Flashing erases the selected drive.** Back up a spare USB stick of at least 2 GB and check its model and capacity. Write the entire ISO in raw or DD mode so both FAT32 volumes are preserved. Copying the ISO as a file will not create them.

Choose the USB stick in the one-time boot menu. The image supports x64 UEFI and legacy BIOS. The bootloader is unsigned. If the machine requires Secure Boot, check your firmware policy and have the BitLocker recovery key available before changing any settings. Choose **Basic graphics** if Hyprland fails to start.

## On the live desktop

| Key | Tool | What it does |
| --- | --- | --- |
| 1 | Drive check | Checks an unmounted NTFS, ext2/3/4, FAT, exFAT, XFS or Btrfs volume read-only and writes a report to the USB. |
| 2 | Files & imaging | Opens Thunar, GNOME Disks or GParted to copy data, image a drive or review partitions. |
| 3 | Hardware | Lists devices, opens GSmartControl and verifies the compressed Linux system image. |
| 4 | Network & SSH | Configures networking and accepts a trusted public key for a temporary, unprivileged SSH session. |
| 5 | Windows tools | Opens the tools or reports volume and shows the steps to follow in Windows. |

Windows tools also has an experimental **Offline accounts** view. It lists
local account names and local Administrators membership from an unlocked,
unmounted NTFS Windows volume without booting that installation. It mounts the
volume read-only and refuses hives requiring transaction-log replay. The view
can compare accessibility files with a separately supplied reference from the
same Windows build and update level; a match does not authenticate that
reference. Both inspections check the mounted filesystem is read-only and
leave hibernation files and pending journal entries untouched. A recognizable
hibernation marker triggers a warning. A missing or unfamiliar marker cannot
establish that a volume is safe to modify. Results can omit unsaved changes.
**Session audit** lists timestamps, volume identifiers and inspection outcomes
until shutdown. No account names or file contents are logged. The offline
view includes experimental account enable/disable, local Administrators
membership changes and rollback. Changes require an unmounted, clean NTFS
volume with hibernation disabled and a separate writable backup volume. A
verified backup is created before each change; keep it for rollback. Rollback
is refused if the account database or its registry logs have changed since.
These write operations require further Windows VM testing before use on an
installation containing important data. Password clearing is not exposed here.

If a drive appears to be failing, image it to a healthy drive before repeated checks. Use **Open read only** for source files. The live desktop runs in RAM. Copy recovered data to another drive before powering off.

SSH starts disabled. The live account for remote access is `relay`. Compare the displayed host fingerprint before connecting. Stop SSH from the console or restart to end access.

Press **Esc** to return to the console. In Hyprland, **Super+E** opens Files, **Super+C** closes the active utility and **Alt+Shift** switches between Polish and US keyboard layouts. The [Rookfall and Kalwer launchers](docs/desktop-with-addons.png) appear when the [local add-ons](BUILD.md#optional-local-programs) are present.

## Back in Windows

Leave the USB connected and boot the internal drive. If Explorer offers to format an unfamiliar partition, decline. Look for these volume labels.

- **ARIDLOG** stores a dated copy of each check. Open `NEXT.txt` for the latest results and follow-up steps. Treat the reports as private because they can contain drive identifiers and diagnostic output.
- **ARIDTOOLS** contains the native Windows programs and shortcuts for firmware settings, advanced startup, system information and Device Manager. The files have read-only attributes. The volume has no hardware write protection.

### Windows recovery

Run `Recovery.exe` from a signed-in Windows desktop and approve the administrator prompt. The Linux NTFS probe is limited. Use [CHKDSK](https://learn.microsoft.com/en-us/windows-server/administration/windows-commands/chkdsk) for a full Windows check. A restart check runs if Windows finds the selected fixed NTFS volume marked dirty.

Administrators can reset an enabled local user's password or add that user to Administrators. Resetting a password may make EFS files, certificates and saved credentials inaccessible. Read the [account recovery notes](windows/README.txt) first.

### Offline apps

`Install.exe` verifies each installer before launch. Choose 7-Zip, Firefox, VLC, Notepad++, SumatraPDF or Everything. Vendor wizards are the default. Quiet installation is optional and Windows can still request elevation.

| Recovery preview | Offline installer preview |
| --- | --- |
| ![Windows recovery companion with sample accounts and drives](docs/windows-recovery.png) | ![Offline app selection with optional portable programs](docs/offline-apps.png) |

## Test coverage

The reference image booted under QEMU/KVM with emulated USB, UEFI, legacy BIOS and basic graphics. Testing used disposable ext4 and NTFS volumes, a temporary SSH key and the report volume. Hardware compatibility depends on the available drivers. The image includes Mesa and open Intel, AMD and NVIDIA Nouveau drivers.

The Windows interfaces were previewed under Mono with sample data. The unsigned programs target x64 Windows 10 and 11 with .NET Framework 4.7.2 or newer. Account changes, CHKDSK, firmware restarts, UAC, app installations and drive-letter assignment still need Windows testing.

## Assets and notices

The globe uses public-domain [Natural Earth](https://www.naturalearthdata.com/about/terms-of-use/) data. [Archivo Black](art/archivoblack-OFL.txt) and [IBM Plex Mono](art/ibmplexmono-OFL.txt) include their font licenses. The [installer manifest](windows/apps/packages.json) records upstream sources, license links and SHA-256 digests. Installer binaries are downloaded during the build.
