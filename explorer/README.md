# Aridlin Files

Standalone Dither Press file manager for Linux, Windows and Android. Extract the whole desktop archive. Start `Aridlin-Files` on Linux or `Aridlin-Files.exe` on Windows. The desktop launchers accept one or two folder paths.

## Desktop keys

Press **Ctrl+K** or **F1** and type a word or shortcut. Use the arrow keys to select a command and Enter to run it. Esc cancels.

| Keys | Action |
| --- | --- |
| J / K or ↓ / ↑ | Next or previous row |
| Shift+J / Shift+K · Ctrl+A | Add next or previous row to selection · select all |
| L / H or Enter / Backspace | Open or go up |
| Ctrl+L · Alt+Left · Alt+Home | Address bar · back · home |
| F6 or Ctrl+Tab · Ctrl+1 / Ctrl+2 | Switch panes or focus a numbered pane |
| Ctrl+F or / · Esc | Filter the current folder · clear |
| Ctrl+D · Ctrl+P · Ctrl+H | Pin or unpin · places · hidden files |
| Ctrl+K · Space or Shift+F10 | Command search · item menu |
| Ctrl+C / X / V · Ctrl+Shift+C | Copy / cut / paste · copy paths |
| Ctrl+Right · Ctrl+Shift+Right | Copy or move the selection to the opposite pane |
| Ctrl+Shift+M | Select visible names absent from the other folder |
| Ctrl+Shift+V · Ctrl+Alt+H | Compare two files by SHA-256 · copy a digest |
| Ctrl+N · F7 · F2 · Delete | Create file · new folder · rename · trash |
| Ctrl+B · Ctrl+Shift+B · Ctrl+Alt+B | Toggle selection in basket · float basket · clear basket |
| Ctrl+Shift+D · Ctrl+C · Esc | Float selection · copy from shelf · restore |
| Ctrl+Shift+S · Ctrl+Shift+L | Split or rejoin windows · layout and monitors |
| Ctrl+T · Ctrl+W | New window · close |
| F9 or Ctrl+Alt+T · F4 | Terminal in active folder · styled Neovim |

Hold the middle mouse button, then left-click a file. The source window hides. Drag from the small **Drag files** handle into another application, or use Copy to put the files on the system clipboard. Dragging the strip at the top moves the shelf. Restore or Esc brings back the original pane. Files stay in place. The desktop compositor may choose the final position, particularly on Wayland.

### Collect files from several folders

Select files, press **Ctrl+B**, then change folders and do it again. The basket is shared across windows in the same process. Press **Ctrl+Shift+B** to drag the batch or **Ctrl+C** on that shelf to copy the batch as file URLs. The basket remembers paths until cleared or the last window closes. Files renamed or removed elsewhere need to be added again.

### Work across displays

**Layout** switches between Auto, Big screen with a Places rail, and Laptop with a compact toolbar. Auto uses the rail from 1220 pixels wide when height permits. Size constraints take precedence on small displays. Use **Layout → Detach to** to choose a monitor or press **Ctrl+Shift+S** for the next screen. The two panes keep their paths, selections, filters and link for transfers and comparisons. Use the same shortcut again to rejoin. **Ctrl+T** opens an independent window. Use Split there to add a second pane.

For a quick folder comparison, **Ctrl+Shift+M** selects visible entries whose names are missing on the other side. For an exact comparison, select one file on each side or two together, then press **Ctrl+Shift+V**. Copies of regular files are verified with SHA-256. A conflict stops the operation without overwriting an existing item. Escape requests cancellation between files or blocks. Completed files and partial directory trees can remain. Moves use same-volume rename. Across volumes copy first, verify, then trash the originals. Delete requires confirmation and an available system trash.

F9 launches Ghostty at the active path if installed on PATH. Windows falls back to Windows Terminal or PowerShell. F4 needs Neovim on PATH and opens the selected file with the recovery suite's Dither Press theme. Terminal programs and Neovim are external dependencies.

## Android

Install the test-signed APK on Android 8 or later. Use **Open folder** or **Ctrl+O** and grant access in the system folder picker. Places remembers the granted roots. Its row menu can forget a folder without deleting the data. Android controls which roots and provider operations are available.

Each window has one pane. Use **Menu → New window** for Android multi-window where supported. Tap a row to open it. Long-press or tap the dots for copy, cut, rename, share, SHA-256 and delete as applicable. Within a window, copy or cut an item, navigate to the destination and choose **Paste**. Moving requires provider support. Android delete is permanent after confirmation. Use Share for handoff to other apps.

With a keyboard, use **J/K** to navigate, **H/L** to go up or open, **Space** for item actions, **Ctrl+K** for the menu, **Ctrl+P** for Places and **Ctrl+F** or **/** for filtering. **Ctrl+C/X/V**, **Ctrl+N**, **Ctrl+T**, **F2**, **F5** and **Delete** handle file and window actions. Press **F1** for the shortcut list.

## Build and test

From the repository root with Python 3.12+ and PyQt6 installed, run the following.

```sh
python3 explorer/app.py
python3 -B explorer/test_app.py
```

For portable desktop builds, use MinGW-w64 and a directory containing both trusted archives produced by [desktop/package.sh](../desktop/package.sh). Only their runtime and license directories are reused. For Android use JDK 17+, the Android 35 platform, SDK build-tools 35.0.0, and zip. Set ANDROID_SDK_ROOT and optionally ANDROID_USER_HOME for the local debug key.

```sh
python3 explorer/package.py /path/to/desktop-archives /path/to/output
bash explorer/android/build.sh /path/to/output
```

To smoke-test a desktop archive, extract it, copy `explorer/smoke.py` to the extracted Aridlin-Files directory, then run it from there with `./runtime/bin/python3.12 -I -B smoke.py scratch` or `runtime\pythonw.exe -I -B smoke.py scratch`. Use a fresh scratch directory each time. Check success.txt or error.txt and the window captures inside that folder.
