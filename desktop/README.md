# Aridlin Recovery Desktop

Extract the entire archive. Start **Aridlin.exe** on x64 Windows 10 or 11, or **./Aridlin** on x86-64 Linux. Both archives include Python and Qt. On Linux, Qt needs a working X11 or Wayland desktop. Use the number keys 1–5, Tab and Escape. J opens the session journal and M switches motion on or off.

Drive check reads physical disk health. Select a partition for filesystem checks. On a failing drive, prioritize imaging before further reads. Windows reports the Windows Storage health state. Run the app as administrator for read-only CHKDSK. Active filesystems can report transient errors. Linux uses lsblk and optional smartmontools, pciutils and usbutils. Read SMART and unmounted filesystem checks request normal desktop authorization through pkexec. The relevant filesystem utility must be installed. No repair flags are used.

System diagnosis can monitor every minute. Save reports before exiting. Unknown readings mean data was unavailable. The partition map shows the currently attached disks. Network adapters reports link state. File checksum calculates SHA-256 and optionally compares a supplied digest. Offline repairs and imaging remain on the recovery USB.

The source launcher is python3 -I desktop/app.py in the repository with PyQt6 installed. For packaging, use a Python 3.12 python-build-standalone venv and matching Windows x64 standalone distribution, with PyQt6 6.8.1, PyQt6-Qt6 6.8.2 and PyQt6-sip 13.10.2 wheels for each platform. Run desktop/package.sh OUT VENV/bin/python WINDOWS_PYTHON_DIR WINDOWS_WHEELS_DIR from Linux with MinGW-w64 and zip. The Windows wheels directory must contain the installed PyQt6 folder. Bundled component licenses are in licenses and art. The globe uses Natural Earth public domain land data.

Drag the top band to move the window, double-click it to maximize or restore, or resize using any edge or corner. The three angular buttons minimize, maximize or restore, and close.
