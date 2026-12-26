# Recovery validation matrix

Record firmware, hardware model, connection type, build and outcome for each run. Keep serial numbers, personal data and private images outside the repository. Use disposable targets.

| Scenario | Evidence | Still to check |
| --- | --- | --- |
| Main menu and diagnostics | Offscreen PyQt preview at 800×600 and 1280×800. Offline QEMU BIOS guest displayed CPU, memory and unavailable sensors. | Low-end hardware, integrated and discrete graphics, real battery and temperature thresholds |
| RAM | A real memtester pass through the Qt dialog reported 8 MiB sampled on both the host and UEFI guest. The host journal recorded Completed. A 16 MiB request was capped to the host lock limit. | Extended physical memory coverage and injected errors |
| Disk rescue | QEMU virtio read-only 48 MiB random source to separate 352 MiB ext4 partition. After shutdown the extracted output matched the original byte for byte and by SHA-256. A second New image stopped without overwriting. | SATA, NVMe, USB bridge identities, failing media, full destinations and hot unplug |
| Interruptions | GNU ddrescue 1.30 interrupted during a rate-limited file copy, resumed with the map and checked for byte equality. | Abrupt power loss at copy, map update, hash and unmount boundaries |
| Boot inspection | UEFI QEMU with a synthetic FAT EFI partition. Detected a bad BCD header, expected loader prefix and firmware order. EFI partition hash unchanged. | Real multi-boot Windows, encrypted volumes, Windows 10 and 11, physical UEFI and legacy boot |
| USB writers | Existing test suites cover the copy and verification logic. | Native Windows and Linux writes, physical readback, boot on both firmware types |
| Rollback | Automated fixture coverage only for this development pass. | Verify backups and Windows outcomes before and after interrupted writes, then test refusal after unrelated changes |
| Releases | Development checks use a verified public 0.4.1 base with a development initramfs. | Build the final release, verify signed downloads, run the full hardware matrix |

The initial diagnostics and rescue checks used local kernel and initramfs injection. The preview uses its own in-memory models.

### Desktop and display checks

- The Windows x64 archive launched from a read-only test disc in an offline Windows 11 guest. Drive check identified the virtual disk and NTFS partition, reported Windows storage health and displayed available space. The rebuilt launcher displayed the custom header. Elevated CHKDSK still needs a native run.
- The packaged Linux UI opened all five tools offscreen. The controls test exercised minimize, maximize, restore and close. A 3840 × 2160 render selected the 1,600-pixel coastline. Physical window movement across mixed-DPI displays remains to be tested.
- A disposable USB overlay retained 125% scale and reduced motion on reboot. A second virtual Hyprland output exercised the stacked layout at 100% and 200% scale. That layout also survived a restart. These checks used a development initramfs. Test hardware hot-plug, docks and physical X11 monitors separately.
- The local development ISO repacked the verified 0.4.1 base, including its offline payloads. The final image passed the repository verifier, booted as a USB in a UEFI VM and opened Display settings from Home.
