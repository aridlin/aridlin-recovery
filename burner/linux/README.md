# Aridlin USB Writer for Linux

Extract the complete archive. Run `./Aridlin-USB` as your desktop user. You can also pass the ISO as the first argument. The writer needs Linux x86-64 kernel 5.16 or later, Python 3.10+, PyQt6, polkit with `/usr/bin/pkexec` and an active desktop authentication agent. Keep the application files in a trusted directory.

1. Choose the original Aridlin ISO. Keep its matching `.iso.sha256` file beside it. Check the digest against the trusted release before proceeding.
2. Connect a removable USB flash drive and unmount its partitions. Refresh and check its model, path and capacity. Fixed disks, active partitions and non-512-byte logical sectors are excluded.
3. Choose **Write USB**, type the exact device path, then select **Erase and write**. **All data on this device will be lost.** Authorize the worker and keep the drive connected until verification completes.
4. After successful verification, unplug and reconnect the drive before using it. Do not boot a drive after a failed or interrupted write.

The writer copies the complete hybrid image, including EFI, ARIDTOOLS and ARIDLOG, then reads back the image length for SHA-256 verification. It does not securely erase unused space. The GUI opens the ISO as the desktop user. Only the write worker requests authorization.

To build from source run `bash burner/linux/package.sh output` at the repository root. Run the synthetic tests with `python3 -m unittest discover -s burner/linux`. They use temporary regular files only.
