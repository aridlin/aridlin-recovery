# Aridlin Recovery

Boot a PC from USB, check a drive, copy files and carry the results back into Windows. Aridlin Recovery pairs a live Arch Linux desktop with two FAT32 volumes that Windows can read.

[Downloads](https://github.com/aridlin/aridlin-recovery/releases/latest) · [Watch the tour](https://github.com/aridlin/aridlin-recovery/releases/latest/download/Aridlin-Recovery-Tour.mp4) · [Dither Press UI kit](https://github.com/aridlin/dither-press) · [Build the ISO](BUILD.md) · [Windows companion](windows/README.txt) · [Offline installer catalog](windows/apps/packages.json)

![Aridlin Recovery running in a UEFI virtual machine](docs/desktop.png)

The native Qt console runs in Hyprland. The Earth rotates using locally stored coastline data. The desktop works offline and includes a basic graphics option for machines that need software rendering.

## Standalone file explorer

[Download Aridlin Files for Linux, Windows and Android](https://github.com/aridlin/aridlin-files/releases/latest)

[Aridlin Files](https://github.com/aridlin/aridlin-files) brings the integrated file panes to Linux and Windows, with a single-pane Android app. Press **Ctrl+K** for commands, **F6** to switch panes and **Ctrl+Shift+S** to detach or rejoin a window.

## Desktop diagnostics on Windows and Linux

[Windows x64 ZIP](https://github.com/aridlin/aridlin-recovery/releases/download/v0.5.0/Aridlin-Desktop-Windows-x64.zip) · [Linux x86-64 archive](https://github.com/aridlin/aridlin-recovery/releases/download/v0.5.0/Aridlin-Desktop-Linux-x86_64.tar.gz) · [SHA-256 checksums](https://github.com/aridlin/aridlin-recovery/releases/download/v0.5.0/SHA256SUMS)

Extract the whole archive and launch **Aridlin.exe** on Windows or **./Aridlin** on Linux. Both downloads include Python and Qt.

[Aridlin Desktop](desktop/) checks the running computer. Select a disk or partition for a drive check, run system diagnosis, explore the partition map, review network links or compare a file with its SHA-256 digest. The header doubles as a draggable title bar. Double-click to maximize or restore. Offline repairs still require the recovery USB.

## Live USB display settings

On Home, press **D** or select **Displays**. Use **Earlier** and **Later** to order active outputs from left to right or top to bottom. Choose a scale per display in Hyprland. **Console here** selects the screen for the recovery window. **Apply** changes this session. Keep the new layout within 15 seconds or the previous arrangement returns. Use **Rescan** after connecting or removing a display.

**Save to USB** applies the changes and writes the layout and reduced-motion preference to `ARIDLOG/DISPLAY.JSON`. This requires a writable, raw-flashed USB with ARIDLOG unmounted. A different set of connector names or resolutions leaves the detected layout in place. The motion setting can still follow you to another machine. Basic X11 mode supports positioning at 100% scale.

The globe uses 400, 800 and 1,600-pixel coastline masks. The dither pattern is drawn at the output pixel density so moving a window between different scales keeps the dots sharp.

## Try the interface on Linux

[Download the x86-64 preview](https://github.com/aridlin/aridlin-recovery/releases/download/v0.4.0-preview.1/Aridlin-Preview-Linux-x86_64.tar.gz), extract it and run `./Aridlin-Preview`. Explore the desktop, copy files, save reports and try account changes and rollback. Sample drives and accounts reset on exit. No USB stick or administrator access is needed. A [smaller Python version and checksums](https://github.com/aridlin/aridlin-recovery/releases/tag/v0.4.0-preview.1) are also available.

Use **↑/↓** or **Home/End** to select a tool, **Enter** or **Space** to open it and **Esc** or **Alt+Left** to return. **Tab** and **Shift+Tab** move between controls. See the [preview guide](preview/) for file and terminal shortcuts.

## Make a recovery stick

Download the ISO, its matching `.iso.sha256` file and the writer for your platform. Keep both image files together on a different drive from the target. Verify the SHA-256 against the release. Both writers copy the complete hybrid layout and verify a full readback.

- **Windows x64** · Run `Aridlin-Writer.exe` as administrator, open the ISO, match the disk number, serial, model and capacity, and enter the exact erase phrase. Close other programs using the USB first. The writer will refuse a device if it cannot establish its identity or lock all partitions.
- **Linux x86-64** · Extract `Aridlin-USB-Linux.tar.gz` and launch `Aridlin-USB` as your desktop user. Unmount the USB partitions, choose the device, confirm its path and authorize the write. See [dependencies and usage](burner/linux/README.md).

The writers support USB devices with 512-byte logical sectors. Use a removable stick for Linux. Wait for verification to finish before unplugging. Leave unused space alone until you have a verified working stick.

To build from source, start with a clean checkout. The [build guide](BUILD.md) covers dependencies, optional programs and VM testing. With the dependencies installed on x86-64 Arch Linux or CachyOS, run these commands from the checkout.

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
| 1 | Drive check | Checks an unmounted NTFS, ext2/3/4, FAT, exFAT, XFS or Btrfs volume read-only and optionally saves the latest report, a dated report or both. |
| 2 | Files & imaging | Opens Aridlin Files, GNOME Disks or GParted to copy data, image a drive or review partitions. |
| 3 | Hardware | Lists devices, opens GSmartControl and verifies the compressed Linux system image. |
| 4 | Network & SSH | Configures networking and accepts a trusted public key for the unprivileged live Linux account. |
| 5 | Windows tools | Deploys portable apps, reviews offline accounts and opens the tools or reports volume. |

**Shell** opens a tiled Ghostty window with Zsh. Use Ctrl+Alt+T in the console or Files, or Super+Return in Hyprland. Super+arrows changes focus and Super+J changes the split. From a file pane, **Shell here** starts in its directory. The border responds to the text cursor. Foot and XTerm are fallback terminals for displays that cannot start Ghostty. See the [shell profile](shell/) and [offline Neovim plugins and keys](editor/).

**Aridlin Files** opens two independent panes. Use Disks to mount a destination,
then select a pane and open Places. Mounted Windows installations have shortcuts
to System32, Users, ProgramData, Program Files and each accessible profile's
AppData. Open read only in Drive check browses a source without writing to it.

Select files with Ctrl or Shift. Right-click for actions or use Ctrl+C / Ctrl+X,
then focus the other pane and press Ctrl+V. The clipboard is local to this
window. Existing names are refused. F2 renames, Ctrl+Shift+N creates a folder,
Ctrl+N creates a file and Delete asks before permanent removal. Use F4 for
Neovim, Ctrl+S to write and Ctrl+Q to quit. Esc closes Files. To replace a regular file on a writable destination, copy one file, right-click the destination and choose **Replace**. The original stays beside it with the suffix `.bak`. An existing backup blocks replacement.

### NTFS tools

Start in **Drive check → NTFS tools** or **Windows tools → NTFS tools**. Choose an unlocked, unmounted Windows volume. If the disk may be failing, image it first. Save important files to a separate healthy disk.

- **Windows BAT** creates `Prepare-NTFS.bat` on ARIDLOG only when requested. Select a scan, a full shutdown or both. The repair choice and corresponding code appear only when the dirty bit is set. Run the generated script manually as administrator in the selected Windows installation, using a trusted USB. It checks the current system volume serial and status before acting. CHKDSK may need to schedule repair at restart. Run the script again after Windows finishes. It only offers shutdown after a clean check. It never forces applications closed or permanently changes the hibernation setting.
- **Inspect file** reads an existing component from the [supported list](live/ntfs_repair.py). Supply the matching x64 file from a trusted copy of the exact Windows build. The tool checks the file format and, for PE files, the component name. It cannot authenticate the publisher or prove build compatibility. Review sizes and hashes. The 64 MiB limit applies to both files. The write replaces the original in place, keeps a sibling `.bak`, then remounts read-only to verify both digests. A pre-existing backup blocks the operation.

**Journal recovery can discard pending changes. Discarding hibernation permanently loses the saved Windows session.** Either can take effect before replacement finishes, even if a later step fails. Each needs separate confirmation. This operation does not guarantee that the disk is clean or Windows will boot. Use [CHKDSK](https://learn.microsoft.com/en-us/windows-server/administration/windows-commands/chkdsk) in Windows afterward. See the [NTFS driver options](https://manpages.debian.org/unstable/ntfs-3g/ntfs-3g.8.en.html) for the risks.

### Restart into Windows Recovery

The [optional WinRE build](BUILD.md#private-windows-recovery-usb) includes Microsoft recovery tools from your own x64 Windows installation media. Use a 4 GB or larger USB stick and write the full image with the writer. Public downloads omit the Microsoft image.

On x64 UEFI, choose **Windows Recovery** at the USB boot menu or **Restart into Windows Recovery** under **Power** or **Windows tools**. Save your work and keep the BitLocker recovery key handy. Leave the USB connected and select it again if the firmware starts the internal drive first. The selection applies to one USB boot. It leaves the installed Windows boot configuration and firmware boot order alone.

If input stops after sign-in, choose a keyboard layout and open **Troubleshoot → Advanced options → Command Prompt**. Run `diskpart`, then `list volume` and `exit`. Use the drive letter beside ARIDTOOLS to run `G:\HID.bat` (replace G as needed). The read-only menu shows recent device installation activity, third-party driver packages, and steps for Safe Mode and System Restore. It works without a Windows login or network connection. Encrypted volumes may need to be unlocked first.

For the PC's own [Windows Recovery Environment](https://support.microsoft.com/en-us/windows/experience/backup-recovery/windows-recovery-environment), hold Shift while selecting **Restart** at the sign-in screen. From a working desktop, **Restart to Recovery** in Recovery.exe requests [Advanced startup](https://learn.microsoft.com/en-us/windows-server/administration/windows-commands/shutdown) after confirmation.

### Offline accounts

The live console remembers permission to list accounts for each attached volume until the console closes. Changes and rollback still require separate approval.

Choose **List accounts**, then select a card with the mouse or arrow keys. A checkmark shows the selected account. **Actions** on a card or Enter opens its account and group controls with the name and RID filled in. Already applied actions are disabled. **Change account** also uses the selected card. Switching volumes or rescanning clears the selection. **Details** shows the inspection output.

| Select an account | Review its actions |
| --- | --- |
| ![Sample offline accounts with Workshop selected](docs/account-cards.png) | ![Workshop account actions with unavailable options dimmed](docs/account-actions.png) |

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
volume with hibernation disabled. Read-only inspections create no backup.
Before an edit, review the size of SAM and its existing transaction logs,
an allowance for allocation and rollback records, and available space.
A single eligible unlocked encrypted volume under `/run/media/live` is
suggested automatically. Otherwise choose a private folder on another
physical drive with Linux permissions (prefer encrypted ext4, XFS or Btrfs).
ARIDLOG is shared FAT32 storage and cannot protect account data.
Keep the verified backup directory and audit file private. Rollback
is refused if the account database or its registry logs have changed since.
These write operations require further Windows VM testing before use on an
installation containing important data. Password clearing is not exposed here.

If a drive appears to be failing, image it to a healthy drive before repeated checks. Use **Open read only** for source files. The live desktop runs in RAM. Copy recovered data to another drive before powering off.

SSH starts disabled on each live boot. Compare the displayed host fingerprint before connecting as `relay`. **SSH ON / DISABLE** in the console header revokes the key and closes relay sessions, even during a disk check. If the console cannot verify shutdown, use **Retry SSH stop** or restart. Rebooting discards the grant. This access never carries over into Windows.

Press **Esc** to return to the console. In Hyprland, **Super+E** opens Files, **Super+C** closes the active utility and **Alt+Shift** switches between Polish and US keyboard layouts. The [Rookfall and Kalwer launchers](docs/desktop-with-addons.png) appear when the [local add-ons](BUILD.md#optional-local-programs) are present.

## Deploy portable apps from Linux

Choose **Windows tools → Offline apps** with Windows fully shut down,
hibernation disabled and the unlocked x64 Windows volume unmounted.
Select a volume and apps, then **Review changes**. The helper checks the
vendor archives on the recovery image against [pinned SHA-256 values](live/appcatalog.py),
validates the target and reports estimated allocation and free space.
**Copy apps** verifies the packages again, writes new folders and checks the
files before publishing each folder. No network connection is needed.

| App | Linux recovery action | Windows launch |
| --- | --- | --- |
| VLC | Portable ZIP, including codecs and plugins | `VLC/vlc.exe` |
| Notepad++ | Portable ZIP with local configuration | `Notepad++/notepad++.exe` |
| SumatraPDF | Single portable executable | `SumatraPDF/SumatraPDF-3.6.1-64.exe` |
| Everything | Portable ZIP, no indexing service installed | `Everything/everything.exe` may request elevation for NTFS indexing |
| 7-Zip | Windows setup required for the packaged shell integration | Use `Install.exe` in Windows |
| Firefox | Windows setup required for the packaged browser registration | Use `Install.exe` in Windows |

After shutdown remove the USB, start Windows and open **Aridlin Apps** at
the root of the chosen volume. Launch the listed executable. Portable copies
have no system-wide registration, automatic startup or installer step.
Existing folders block deployment. To undo, remove only the newly added
app folders, saving any personal settings or files in them first. If an
app fails, check the per-app results before retrying. Completed copies stay
in place. A power interruption can leave a partial `.arid-*` staging folder.
Use a disposable test installation first.

## Back in Windows

Leave the USB connected and boot the internal drive. If Explorer offers to format an unfamiliar partition, decline. Look for these volume labels.

- **ARIDLOG** starts with `START.txt`. A drive check can update `NEXT.txt`, save a dated copy or leave both untouched. Windows BAT is generated separately. Treat the reports as private because they can contain drive identifiers and diagnostic output.
- **ARIDTOOLS** contains the native Windows programs and shortcuts for firmware settings, advanced startup, system information and Device Manager. The files have read-only attributes. The volume has no hardware write protection.

### Windows recovery

Run `Recovery.exe` from a signed-in Windows desktop and approve the administrator prompt. The Linux NTFS probe is limited. Use [CHKDSK](https://learn.microsoft.com/en-us/windows-server/administration/windows-commands/chkdsk) for a full Windows check. A restart check runs if Windows finds the selected fixed NTFS volume marked dirty.

While `Recovery.exe` is open it shows the local Windows OpenSSH Server service and startup mode. **Disable SSH permanently** asks for confirmation, stops the service and verifies that startup is disabled. This affects everyone using that service. It stays off across restarts unless an administrator or policy changes the setting. The button leaves keys, firewall rules and other SSH servers alone. Existing connections may survive. The companion does not install a server, change sign-in or start automatically.

Administrators can reset an enabled local user's password or add that user to Administrators. Resetting a password may make EFS files, certificates and saved credentials inaccessible. Read the [account recovery notes](windows/README.txt) first.

### Offline apps

`Install.exe` verifies each installer before launch. Choose 7-Zip, Firefox, VLC, Notepad++, SumatraPDF or Everything. Vendor wizards are the default. Quiet installation is optional and Windows can still request elevation.

| Recovery preview | Offline installer preview |
| --- | --- |
| ![Windows recovery companion with sample accounts and drives](docs/windows-recovery.png) | ![Offline app selection with optional portable programs](docs/offline-apps.png) |

## Test coverage

The reference image booted under QEMU/KVM with emulated USB, UEFI, legacy BIOS and basic graphics. Testing used disposable ext4 and NTFS volumes, a temporary SSH key and the report volume. Hardware compatibility depends on the available drivers. The image includes Mesa and open Intel, AMD and NVIDIA Nouveau drivers.

The [tour](https://github.com/aridlin/aridlin-recovery/releases/latest/download/Aridlin-Recovery-Tour.mp4) was recorded with 0.2.0 using disposable files, sample disks and accounts. Destructive actions are previews. The NTFS tests used disposable filesystems with dirty and hibernation markers. A successful byte comparison on these test volumes does not establish that a real Windows installation will boot.

In a disposable UEFI VM, the optional WinRE build restarted into Windows Recovery, ran `HID.bat` against the offline Windows installation and returned to Aridlin on the next boot. Selecting an account and opening its action menu were tested without applying account changes.

The Windows interfaces were previewed under Mono with sample data. The Linux writer was exercised on an emulated USB drive. Physical media, native Windows writing and the Windows follow-up batch file still require testing. The unsigned programs target x64 Windows 10 and 11 with .NET Framework 4.7.2 or newer. Account changes, CHKDSK, firmware restarts, UAC, app installations and drive-letter assignment still need Windows testing.

## Assets and notices

The globe uses public-domain [Natural Earth](https://www.naturalearthdata.com/about/terms-of-use/) data. [Archivo Black](art/archivoblack-OFL.txt) and [IBM Plex Mono](art/ibmplexmono-OFL.txt) include their font licenses. The [installer manifest](windows/apps/packages.json) records upstream sources, license links and SHA-256 digests. Installer binaries are downloaded during the build.

## System diagnosis

Choose **Hardware → System diagnosis** for a read-only scan of the CPU, RAM capacity, PCI graphics, USB devices, network links, thermal sensors, batteries and drive health. The live helper requests SMART attributes and health without starting self-tests. Some USB bridges and sleeping drives may provide no readings. **Unknown** means no reliable conclusion. A pass refers only to the drive's reported health. Recorded media errors and pending sectors take priority over a passing SMART flag.

Use **Monitor every 60 s** for repeat scans while the screen stays open. **Details** shows the structured measurements. **Save report** writes a new text report in a directory you choose and verifies the bytes. Keep reports private. Thermal warnings use the sensor's own critical limit. Battery capacity below 80% of design and available RAM below 256 MiB are review thresholds.

**RAM test** runs one optional memtester pass over at most 128 MiB and one eighth of currently available RAM, capped by the session’s memory lock limit. It does not test all memory. Stop it to release the allocation. The [roadmap](ROADMAP.md) tracks wider diagnostics and recovery work.

## Disk rescue and partition map

In **Files & imaging → Partition map**, pick a disk and select a segment or move through the device rows with the keyboard. Tiny partitions are enlarged so they can be selected. The rows show sizes and start sectors. The tree describes what Linux can currently see, including detected RAID members, LVM, BitLocker and LUKS. It does not activate arrays or unlock volumes.

**Disk rescue** is an experimental disk-to-image workflow. Use a trusted, separate ext4 partition with free space for the whole source plus 64 MiB. Unmount every volume on both disks. The live USB is excluded. Disks need a distinguishable serial number or WWN. Review both device names and sizes carefully.

1. Choose **New image** to run a GNU ddrescue pass without scraping. The source opens read-only. The target partition mounts privately for the copy. No formatting is performed.
2. **Pause** requests a clean stop. Wait for the map to be saved and the operation to finish before unplugging anything. Keep the private, root-owned `Aridlin-Rescue-*` directory intact, including `source.json`, `image.raw` and `rescue.map`. Protect the destination as carefully as the original.
3. **Resume** uses the map and retries bad sectors once. Only resume with the unchanged source and destination. Matching drive identifiers do not prove file contents are unchanged. Inconsistent or missing maps require manual review. Unreadable areas are shown separately.
4. A complete map and correct length trigger a full SHA-256 read of the output. Use `sha256sum -c image.sha256` in the rescue directory for later integrity checks. The digest covers the image. The source is not reread for comparison.

Only image files are supported in this workflow. Physical disks, power loss and defective media still need validation. Automated tests use disposable files. To include the interruption test, install GNU ddrescue on the development host.

## Windows boot check

**Windows tools → Boot check** inspects unmounted NTFS volumes and FAT EFI system partitions read-only. It looks for Windows installations, loader files, the boot manager and the BCD registry header. It also reads the firmware's UEFI boot order when available. Encrypted, in-use and inaccessible volumes are reported separately. An unexpected header is a reason to investigate. The check cannot authenticate a file, parse the full BCD configuration or predict a successful boot. It makes no firmware or Windows changes.

## Guide, journal and motion

From Home, press **G** for six guided starting points or keep using the numbered tools directly. A storage warning in the latest system scan selects the failing-disk route. Check the actual device before acting. The guide opens existing tools and never starts a repair automatically.

Press **J** for the session journal. The live console and Files share operation names, timestamps and outcomes in the live user's runtime directory. Refresh after work in another window. No file paths, names, credentials or command output are recorded in this timeline. It is separate from the verified backups and their audit records. Save a report on a persistent volume to keep the timeline across reboots. Without a private runtime directory, history is limited to the current process.

Press **M** on Home to toggle reduced motion. Still mode pauses the globe, suppresses page wipes and reduces decorative motion in the console and newly opened Files windows. It leaves progress and warnings visible.
