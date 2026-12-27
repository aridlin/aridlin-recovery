# Live Zsh

Start `/usr/bin/zsh -i` as the live desktop user. The login shell on the first console still starts the desktop. History is kept in memory per shell. Configuration changes last until reboot.

The two-line Powerlevel10k prompt uses a Nerd Font, short paths, command status, duration, jobs and local time. It uses only the bundled Git status daemon, with downloads disabled. Linux consoles and images without the theme get a two-line native prompt. The startup banner adapts to the terminal size. Set `POTATO_BANNER_SHOWN=1` before starting Zsh to skip it.

| Input | Result |
| --- | --- |
| `ahelp` or `ahelp edit` | List or filter the aliases active in this shell |
| `swayhelp` | Show the current desktop shortcuts |
| Ctrl+Left / Ctrl+Right | Move one word |
| Delete | Delete forward in Emacs and Vi keymaps |
| Tab | Complete commands and paths, matching uppercase with lowercase |
| `..`, `cd. 3` | Go up one or three directories |
| `files`, `explorer` | Open lf or Yazi |
| `edit`, `mpad` | Open Neovim or Micro |
| `edzsh`, `srcme` | Edit or reload the profile |
| `netman`, `smon` | Open NetworkManager or btop |
| `calc 'sqrt(144)'` | Evaluate a bc expression |
| `command \| c` | Show the output and copy it to the desktop clipboard |

The shell makes no startup network requests. The optional `weather` alias contacts wttr.in only when invoked. Clipboard support selects wl-clipboard on Wayland or xclip on X11.

The live image provides Zsh, zsh-autosuggestions, zsh-syntax-highlighting, Powerlevel10k, a Nerd Font and Fastfetch. The shell files are under `overlay/home/live`. The two text files in `.config/zsh` supply the banner and randomized potato facts.

Open **Shell** or press **Ctrl+Alt+T** from the console or Files. The active file pane determines the working directory. Hyprland uses its dwindle layout. Use **Super+Return** for another shell, **Super+arrows** to focus a neighboring tile and **Super+J** to rotate the split. **Super+Space** toggles floating. Basic graphics uses Openbox and pairs the shell with a maximized console or file window. Close the shell to restore the previous view.

The [Ghostty configuration](../overlay/home/live/.config/ghostty/) includes the cursor-responsive frame and warp. The [Dither Press kit](https://github.com/aridlin/dither-press) has a standalone copy. The live user has ordinary permissions. The shell does not elevate commands automatically.
