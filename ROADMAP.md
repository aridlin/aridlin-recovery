# Aridlin Recovery

Aridlin Recovery should feel like one dedicated, offline-first recovery system. **Cinematic presentation, utilitarian interaction.** A user should be able to diagnose a problem, choose a recovery path, verify the result and save a report without leaving the suite.

### Starting point

At 4560ed5 the live desktop has hardware and network summaries, read-only drive checks, dual-pane Files, scoped account rollback estimates and a Linux picker for four portable Windows apps. The live package list includes ddrescue, TestDisk, rsync, smartmontools and nvme-cli. Packaging a tool is only the first step. Track the native workflow and its verification here. Earlier work includes #1, #2, #3, #4 and #5.

### Implementation checkpoints

Each checklist item below stays open until its full scope has been verified.

| Stage | Available in the development checkout | Remaining validation or capability |
| --- | --- | --- |
| 1 · Diagnostics | System diagnosis, minute refresh, sensor and storage warnings, bounded RAM test, export | Physical SMART, NVMe, battery and thermal coverage, longer tests |
| 2 · Storage | Interactive partition tree, disk-to-image ddrescue, map, pause, resume and SHA-256 | Physical failing disks, additional destination filesystems, cloning and migration |
| 3 · Startup | Read-only installation discovery, EFI and BCD header checks, firmware order | Full BCD validation, EFI backups and guided repair |
| 4 · Session | Six guided entry points, shared live journal, text export, reduced motion | Persistent sessions, Windows report import, richer recommendations and telemetry |

The remaining checks include physical validation and power-loss recovery. Use the [test matrix](docs/validation.md) to record evidence.

### First priorities

- [ ] **System diagnostics.** Run one read-only pass from Hardware. Identify CPU, GPU, USB devices and RAM. Read SMART and NVMe health, temperatures and battery condition. Flag warnings with the measurement and reason. Distinguish unavailable sensors from passed checks. Export the inventory and results. Offer memory testing separately with progress and cancellation.
- [ ] **Disk rescue and imaging.** Add a native GNU ddrescue view with a live dithered surface map, bytes recovered, skipped and unreadable, and persistent rescue mapfiles. Support images, disk cloning and migration. Check source and destination identity, capacity and overlap before writing or resuming. Verify the destination and preserve a record of unreadable areas.
- [ ] **Windows boot recovery.** Discover Windows installations automatically. Inspect boot configuration, EFI partitions and UEFI entries. Back up the affected EFI files, show the proposed repair and risks, then verify the result. Test multiple installations and a missing boot entry on a disposable disk.
- [ ] **Physical validation.** Maintain a test matrix for UEFI, legacy BIOS and low-end systems. Include real USB writing and readback on Windows and Linux, booting the written device, and Windows recovery operations. Record physical and virtual results separately.
- [ ] **Backup and rollback reliability.** Mount read-only by default. Validate recovery destinations, show required space, verify scoped backups before a write and check results afterward. Exercise interrupted transfers, sudden power loss and rollback after partial changes. Confirm unrelated files remain untouched.

### Inspection and guided recovery

- [ ] **Offline event viewer.** Browse Windows event logs by time, source and severity. Correlate failed updates with relevant events and offer guided Windows Update recovery.
- [ ] **Crash dump inspector.** Show BSOD stop codes, dump metadata and associated events. Clearly separate observed evidence from suspected causes.
- [ ] **Encrypted volume manager.** Detect BitLocker and LUKS and display lock and mount states throughout the suite. Support user-supplied authorized BitLocker recovery keys and LUKS passphrases. Keep secrets out of reports, raw output and session history.
- [ ] **Deleted files and partitions.** Recover lost partitions and deleted files. Integrate PhotoRec with type filters, recovered-file previews and a verified destination separate from the source.
- [ ] **Partition topology and file tools.** Draw an interactive disk and partition diagram with RAID and LVM discovery. Browse Btrfs snapshots, mount ISOs read-only, analyze disk usage, find duplicate files and verify checksums.
- [ ] **Recovery journal.** Persist diagnostic results, repairs, backups, rollbacks and transfers in a timeline with warnings and errors. Export a shared report readable on Linux and Windows. Give technical users a raw-output view with sensitive values removed.
- [ ] **Guided recovery.** Keep manual tools available. Offer paths for Windows failing to boot, a failing disk, lost files, Windows crashes, network failures and a full diagnosis. Base recommendations on findings. Explain risks before a change and verify each outcome before suggesting the next step.
- [ ] **Windows system and driver management.** Inspect installed drivers, export driver backups and show restore points. Provide read-only views of registry settings, startup apps, services and scheduled tasks. Integrate DISM and SFC in a supported Windows recovery environment and import the results into the session.
- [ ] **Windows profile backup.** Select profiles and folders, estimate space, validate the destination and report copied, skipped and failed files. Verify a sample restore.

### Connectivity, packages and presentation

- [ ] **Network diagnostics.** Show interface cards, DNS, gateway, connectivity and optional throughput tests. Distinguish the live Linux connection from the selected Windows installation's network settings. Keep offline checks useful without internet access.
- [ ] **Interactive telemetry.** Adapt the globe to the selected task and use real measurements when available. Reuse the account-card interaction for hardware, network interfaces and Windows installations.
- [ ] **Custom offline bundles.** Define Aridlin application manifests with architecture detection, dependencies, installation methods, package freshness, checksums and redistribution review. Clearly identify portable copies and programs that require Windows setup.
- [ ] **Additional apps.** Review CrystalDiskInfo, HWiNFO, CPU-Z, GPU-Z, Sysinternals Suite, WinSCP, PuTTY, WizTree, Microsoft Safety Scanner, Visual C++ Redistributables and .NET Desktop Runtime individually. Record license, supported architectures, offline usability and update requirements before bundling.
- [ ] **Remote backups.** Support SMB shares, SFTP transfers and rsync backups to remote destinations. Test disconnects, retries, incomplete transfers and destination verification.
- [ ] **Advanced benchmarking.** Offer opt-in hardware benchmarks, live temperatures, cancellation and comparable results in the report. Keep stress testing separate from diagnosis.
- [ ] **Dither Press refinements.** Preserve industrial retrofuturism, green and cream, ordered dithering, halftones, angular panels and clipped corners. Use amber warnings and red destructive actions with text and icons. Keep keyboard navigation, focus and low-resolution readability consistent across native tool interfaces. Preserve cinematic transitions with reduced motion and a lightweight rendering path. Avoid generic rounded cards. Keep measurements and actions readable before adding decoration.

### Release checks

- [ ] Run automated regression tests, including the preview and keyboard paths. Track missing real-hardware coverage explicitly.
- [ ] Sign releases, publish checksums and verify signatures and checksums from downloaded assets. Confirm a modified image fails verification.
