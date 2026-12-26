# Aridlin Recovery · Linux UI preview

Extract the archive and run `./Aridlin-Preview` from its folder. The x86-64 download includes Python and Qt. On a minimal X11 desktop install the distribution's XCB cursor library if Qt requests it. For the small source package, install Python 3.10+ and PyQt6. From a repository checkout run `python3 -B preview/preview.py`.

This is a desktop simulation. All devices, files, users, connections and operations live in memory. Quit or choose Power → Restart to start fresh. Power off closes the preview. Neither action restarts the computer. The terminal interprets a small set of commands, and F4 opens a text editor with Ctrl+S and Ctrl+Q. No system shell, Neovim process, network service or privileged helper is launched.

- Use ↑ and ↓, Home and End, then Enter or Space. The number keys 1–5 open sections. Tab and Shift+Tab move between controls. Esc or Alt+Left goes back one level.
- In Drive check, save a report for Studio, then open Windows tools → Open reports to read it. Compare the Windows and Studio drive checks.
- In Windows tools → Offline apps, select portable packages, review space and simulate a copy. Browse Windows / Aridlin Apps in Files. The preview creates sample entries in memory only.
- Open Offline accounts and use a card's Actions button or select with the arrow keys and press Enter. Try changing the sample account, checking Session audit, and rolling back.
- In Files, use F6 to switch panes and Shift+F10 to open the context menu. Copy a folder from Windows to Archive. Ctrl+L edits the path. Ctrl+Alt+T opens the terminal.
- In Network & SSH, try connecting Wi-Fi, then turn sharing on and off from the header.

## Building the archives

Run `bash preview/package.sh /absolute/path/to/output` for the lightweight source archive. To bundle the runtime, pass a second argument pointing to the absolute path of a clean Python virtual environment's interpreter. The Linux x86-64 build uses a relocatable CPython 3.12.13 from python-build-standalone with `PyQt6==6.8.1`, `PyQt6-Qt6==6.8.2`, and `PyQt6-sip==13.13.2`. Build on a system with the SPDX GPL-3.0 text in /usr/share/licenses/spdx. The script includes the UI source in both archives.

## Components

[PyQt6](https://pypi.org/project/PyQt6/6.8.1/#files), [Qt](https://download.qt.io/archive/qt/6.8/6.8.2/), [SIP](https://pypi.org/project/PyQt6-sip/), [CPython](https://github.com/astral-sh/python-build-standalone) and ICU are third-party components. Runtime notices are included in the bundled edition. Font licenses are in art. The globe uses Natural Earth public domain coastline data.

Hardware → System diagnosis opens a virtual system with a pending-sector warning, an unavailable reader and a healthy NVMe drive. Filter the findings, save a report and open it from ARIDLOG. The RAM test in this preview is simulated.

In Files & imaging, select a partition on the map or start Disk rescue. Pause the virtual job, check Archive in Files, then resume it with the same source. The preview never opens real disks.

Press G for guided starting points, J for the recovery journal and M for reduced motion. The sample warning in System diagnosis selects the failing-disk guide. Reports are saved in the virtual ARIDLOG folder. In Windows tools, Boot check reflects the loader files present in the sample tree.
