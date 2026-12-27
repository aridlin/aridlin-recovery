# Aridlin Files

[Download for Linux, Windows and Android](https://github.com/aridlin/aridlin-files/releases/latest) · [Dither Press](https://github.com/aridlin/dither-press) · [Aridlin Recovery](https://github.com/aridlin/aridlin-recovery)

Standalone Dither Press file manager for Linux, Windows and Android. Extract the whole desktop archive. Start `Aridlin-Files` on Linux or `Aridlin-Files.exe` on Windows. The desktop launchers accept one or two folder paths.

## Desktop keys

Press **Ctrl+K** or **F1** and type a word or shortcut. Use the arrow keys to select a command and Enter to run it. Esc cancels.

| Keys | Action |
| --- | --- |
| J / K or ↓ / ↑ | Next or previous row |
| Shift+↑ / ↓ or Shift+K / J | Extend or shrink a continuous range |
| Ctrl+↑ / ↓ · Ctrl+Space | Move the cursor without changing selection · toggle the current row |
| Ctrl+Shift+↑ / ↓ | Add a range to the existing selection |
| Home / End · Page Up / Page Down | Jump to an edge or move one page. Shift and Ctrl also work here. |
| Ctrl+A · Ctrl+Shift+A | Select all · clear selection |
| ← / → · Ctrl+← / → | Go up or enter a folder · focus the left or right pane |
| L / H or Enter / Backspace | Open or go up |
| Ctrl+L · Alt+Left · Alt+Home | Address bar · back · home |
| F6 · Ctrl+1 / Ctrl+2 | Switch panes or focus a numbered pane |
| Ctrl+F or / · Esc | Filter the current folder · clear |
| Ctrl+D · Ctrl+P · Ctrl+H | Pin or unpin · places · hidden files |
| Ctrl+K · Shift+F10 | Command search · item menu |
| Space · Left / Right · Esc | Quick preview · previous / next file · close |
| Ctrl+M · Ctrl+Shift+I | Mixed view · cycle videos / images / all |
| Ctrl+C / X / V · Ctrl+Shift+C | Copy / cut / paste · copy paths |
| Ctrl+Alt+C · Ctrl+Alt+M | Copy or move the selection to the opposite pane |
| Ctrl+Shift+M | Select visible names absent from the other folder |
| Ctrl+Shift+V · Ctrl+Alt+H | Compare two files by SHA-256 · copy a digest |
| Ctrl+N · F7 · F2 · Delete | Create file · new folder · rename · trash |
| Ctrl+B · Ctrl+Shift+B · Ctrl+Alt+B | Toggle selection in basket · float basket · clear basket |
| Ctrl+Shift+D · Ctrl+C · Esc | Float selection · copy from shelf · restore |
| Ctrl+Shift+S · Ctrl+Shift+L | Split or rejoin windows · layout and monitors |
| Ctrl+T · Ctrl+W · Ctrl+Shift+T | New tab · close active tab · reopen tab |
| Ctrl+W on the last tab · Alt+F4 | Leave Mixed view or keep the last tab open · close window |
| Ctrl+Tab · Ctrl+Shift+Tab | Next or previous tab in this pane |
| Alt+Down · Ctrl+Alt+N | Folder history · new window |
| Alt+Enter · Ctrl+G | File details · Git inspection |
| F9 or Ctrl+Alt+T · F4 | Terminal in active folder · styled Neovim |

Drag from an unselected row or the icon gutter to select a range. Hold at the top or bottom edge to scroll. Ctrl-click toggles individual rows and Shift-click extends the range. Drag selected names to transfer the group. In Mixed view you can also sweep across thumbnails. **Ctrl+A** selects the entire filtered list, including items without thumbnails.

Hold the middle mouse button, then left-click a file. The source window hides. Drag from the small **Drag files** handle into another application, or use Copy to put the files on the system clipboard. Dragging the strip at the top moves the shelf. Restore or Esc brings back the original pane. Files stay in place. The desktop compositor may choose the final position, particularly on Wayland.

### Tabs, history and Places

Each pane keeps its own tabs. Reorder them by dragging. Middle-click a tab to close it. Switch tabs to restore the folder, filter, sort, selection, scroll position and view. Click a path segment to go there or middle-click it to open it in a tab. Ctrl+L edits the full path.

Left-click the drive or folder emblem for the current tab’s recent folders. Drag a history entry onto a pane to navigate, or onto the tab strip to open it there. An already open folder in that pane is focused. Drop a folder on Places to save a favorite. The + beside Places toggles the current folder. Right-click a favorite to remove it.

Places refreshes automatically. Linux uses lsblk and requests mounts through udisksctl. Windows uses the Storage PowerShell module to list eligible partitions. Choosing Mount requests administrator approval to assign a persistent drive letter. Protected partitions, locked volumes and unsupported filesystems may be absent. No drive is mounted just by opening Files.

In a Git working tree, use the Git button for local status, unstaged or staged diffs and recent history. Status updates change labels in Details. Install Git on PATH for inspection. Alt+Enter shows the selected item’s path, size, permissions and modification time, with media information where ffprobe is available.

### Find a clip or document

Downloads and Documents open newest first. Other folders open by name. Middle-click the drive or folder emblem in the active pane or choose **Layout → Mixed view**. The left side keeps the full sortable Details list and its normal row height. Only visible rows with a working thumbnail get a connector and a preview on the right. The other pane keeps its folder. Scroll over either side, click a thumbnail to select its row, or double-click it for a larger preview. Click the **Mixed** heading or press **Ctrl+Shift+I** to cycle between videos, images and all previews. This filters only the right side.

Press **Space** in either view. Use **Left / Right** or **J / K** to browse the folder with the preview open. Press **Space** again to return. Text and archive previews are excerpts. Office previews use embedded thumbnails or extracted text. PDF previews use the first page with Poppler. Video playback is silent and requires FFmpeg. On Linux, install FFmpeg, Poppler's `pdftoppm` and icoutils' `wrestool` for video, PDF and EXE previews. Windows can use the installed Shell thumbnail providers and reads EXE icon resources in a separate process.

Directory scans run separately from the four preview workers. The in-memory preview cache targets 96 MiB. Image thumbnails can remain after the source drive is removed. The disk cache is periodically trimmed to 128 MiB under `thumbnails-v1` in the application cache. Set `ARIDLIN_FILES_CACHE` to choose another parent folder. Close Files before removing that cache folder.

### Collect files from several folders

Select files, press **Ctrl+B**, then change folders and do it again. The basket is shared across windows in the same process. Press **Ctrl+Shift+B** to drag the batch or **Ctrl+C** on that shelf to copy the batch as file URLs. The basket remembers paths until cleared or the last window closes. Files renamed or removed elsewhere need to be added again.

### Work across displays

**Layout → Laptop** puts navigation on the left and file actions on the right. The drive artwork shares the tab row and Details uses 32-pixel rows. Press **Ctrl+\** or click **Focus** to expand the active pane. **Both** restores the split. Below 890 pixels wide, use **Switch**, **F6** or **Ctrl+1 / Ctrl+2** to move between folders. Both keep their tabs and selections.

**Auto** uses Big screen with a Places sidebar at 1220 × 790 and above. Smaller windows use Laptop. Use **Layout → Detach to** to choose a monitor or press **Ctrl+Shift+S** for the next screen. The two panes keep their paths, selections, filters and link for transfers and comparisons. Use the same shortcut again to rejoin. **Ctrl+Alt+N** opens an independent window. Use Split there to add a second pane.

For a quick folder comparison, **Ctrl+Shift+M** selects visible entries whose names are missing on the other side. For an exact comparison, select one file on each side or two together, then press **Ctrl+Shift+V**. Copies of regular files are verified with SHA-256. A conflict stops the operation without overwriting an existing item. Escape requests cancellation between files or blocks. Completed files and partial directory trees can remain. Moves use same-volume rename. Across volumes copy first, verify, then trash the originals. Delete requires confirmation and an available system trash.

F9 launches Ghostty at the active path if installed on PATH. Windows falls back to Windows Terminal or PowerShell. F4 opens the selected file inside Files using Neovim on PATH. The desktop packages include a Dither Press configuration and three offline plugins. **mini.pairs** closes brackets and quotes, **mini.ai** extends text objects (try **ciq** inside quotes), and **flash.nvim** jumps to a match with **Space J**. Press **Ctrl+S** to save, **Ctrl+Shift+V** to paste or **Ctrl+Q** to return to the file list. Neovim asks before closing a modified buffer. F9 and F4 work independently.

## Updates

Open **Layout → Updates** on desktop or **Workspace → Updates** on Android to check now or disable automatic updates. At startup, packaged apps check GitHub at most once a day for stable `files-vX.Y.Z` releases. Builds through 0.3.4 use the original Recovery feed. Version 0.3.5 is available from both repositories so existing installations can switch over. From 0.3.5 onward, Files checks the standalone Files repository. Both feeds ignore prereleases and verify the download size and SHA-256 against GitHub release metadata.

On desktop, extract Files in a writable location. New versions are unpacked under `.updates` in the original installation. Reopen the original launcher to activate a staged update. To return to the original build, close Files and move `.updates/current` aside, then disable automatic updates. Source checkouts only check on request.

On Android, the app verifies the package name, version and signing certificate, then offers the Android installer. Installation requires your approval. The existing Android builds use a test key. Keep the same signing key across releases.

## Android

Install the test-signed APK on Android 8 or later. Opening an APK in Files hands it to the Android package installer. Android may ask you to allow installs from this source. Files never approves an installation for you. On Android 11 and later, turn on **Allow access to manage all files** when prompted, or open **Menu → Storage access** later. Places lists internal shared storage and mounted volumes. Android still protects other apps’ private data. Android 8–10 use the legacy storage permission. **Add** or **Ctrl+O** still opens the folder picker for providers or narrower grants.

Each window has one pane. Use the tab count at the top to add, switch or close tabs. The list icon toggles compact rows. Tap the folder title for ancestors and pinning, a file thumbnail for details, or the magnifier to filter. The striped button opens the menu. Folder reads, sorting and filtering run off the UI thread. Image, video and PDF thumbnails load on two background threads with a 12 MiB memory cache. Folder transitions and panels follow the system animator setting. Use **Menu → New window** for Android multi-window where supported. Tap a row to open it. Tap the dots for single-item actions. Long-press a name or thumbnail and slide to mark a range. Drag back to shrink it, or hold near an edge to scroll. Long-press a checked row to unmark a range. Tap individual rows to toggle them. The bottom bar clears, selects all, copies, cuts, shares files or deletes with confirmation. Back exits selection. Within a window, copy or cut an item, navigate to the destination and choose **Paste**. Moving requires provider support. Android delete is permanent after confirmation. Use Share for handoff to other apps.

With a keyboard, use **Shift+↑/↓** to extend selections, **Ctrl+↑/↓** to move the cursor, **Ctrl+Space** to toggle, **Ctrl+A** to select all, and **Ctrl+Shift+A** to clear. **Ctrl+←/→** switches tabs. Use **J/K** to navigate, **H/L** to go up or open, **Space** for item actions, **Ctrl+K** for the menu, **Ctrl+P** for Places and **Ctrl+F** or **/** for filtering. **Ctrl+T**, **Ctrl+Tab** and **Ctrl+W** create, switch and close tabs. **Ctrl+C/X/V**, **Ctrl+N**, **F2**, **F5** and **Delete** handle file actions. Press **F1** for the shortcut list.

### Android code editor

Open a source or text file, or select **Edit text** / **F4**. Tap the mode indicator or press **Esc** for Normal mode. Use **i** to insert, **v** to select, and **h j k l**, **w b e**, **0 $**, **gg G** to move. Counts work with motions and line operators. Try **cw**, **dw**, **dd**, **yy**, **p**, **u** and **Ctrl+R**. Hold the mode indicator or press **:** in Normal mode for commands. Try **:help**, **:42**, **:w**, **:wq**, **:q** or **:q!**.

The editor includes line numbers, code colouring, automatic indentation, a scrollable punctuation row, find and replace, and **Ctrl+S**. It accepts UTF-8 and BOM-marked UTF-16 text up to 1 MiB. It checks the source again before saving and verifies the result. Shared-storage saves use a sibling temporary file and atomic replacement. Other providers control their own write semantics.

The APK contains [modified native word motions](explorer/android/native/motions.c) from [Neovim 0.11.5](https://github.com/neovim/neovim/blob/v0.11.5/src/nvim/textobject.c) with the [upstream license](explorer/android/native/NEOVIM-LICENSE.txt). The port walks the Android UTF-16 buffer, with simplified character classes and no folds. Android implements modes, operators, editing and undo. There is no Termux dependency, Lua runtime or plugin host.

## Build and test

From the repository root with Python 3.12+, PyQt6 and msgpack installed, run the following.

```sh
python3 explorer/app.py
python3 -B explorer/test_app.py
```

For the desktop plugin tests and packaging, set `ARID_EDITOR_PLUGINS` to a directory containing the `mini.ai`, `mini.pairs` and `flash.nvim` Git checkouts at the revisions in [plugins.lock](editor/plugins.lock). The default is `~/.local/share/nvim/lazy`. The package builder reads the pinned Lua sources and licenses from Git.

For portable desktop builds, use MinGW-w64 C and C++ compilers and a directory containing both trusted archives produced by [Aridlin Recovery’s desktop packager](https://github.com/aridlin/aridlin-recovery/blob/v0.5.0/desktop/package.sh). The [0.5.0 desktop archives](https://github.com/aridlin/aridlin-recovery/releases/tag/v0.5.0) are compatible. Use `Aridlin-Desktop-Linux-x86_64.tar.gz` and `Aridlin-Desktop-Windows-x64.zip` and verify their checksums. Only their runtime and license directories are reused. For Android use a Linux JDK 17+ with JNI headers, Clang, LLD, llvm-readelf, the Android 35 platform, SDK build-tools 35.0.0, and zip. Set JNI_INCLUDE to the JDK include folder if javac comes from a runtime without headers. Set ANDROID_SDK_ROOT and optionally ANDROID_USER_HOME for the local debug key.

```sh
python3 explorer/package.py /path/to/desktop-archives /path/to/output
bash explorer/android/build.sh /path/to/output
```

To smoke-test a desktop archive, extract it, copy `explorer/smoke.py` to the extracted Aridlin-Files directory, then run it from there with `./runtime/bin/python3.12 -I -B smoke.py scratch` or `runtime\pythonw.exe -I -B smoke.py scratch`. Use a fresh scratch directory each time. Check success.txt or error.txt and the window captures inside that folder.
