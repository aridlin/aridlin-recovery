# Recovery editor

`plugins.lock` pins GitHub projects, exact commits and upstream license files. The image contains selected runtime directories and each plugin's license. It does not contain checkouts, local changes, desktop modules, personal dictionaries or clipboard databases.

From the repository root, stage an offline copy from existing Git checkouts whose origins match the manifest.

```sh
python3 editor/stage.py "$work/root" --local "$HOME/.local/share/nvim/lazy"
```

Omit `--local` to fetch the pinned commits directly from the listed public upstream projects. Build before compressing the root filesystem. The destination is `$work/root/opt/arid-editor`. Rebuilding replaces this directory. The regular bundle contains 47 plugins. The optional `--personal-themes` flag requires local checkouts and adds two themes whose pinned trees lack redistribution notices. Do not distribute that image.

Neovim loads the bundled profile through `live/press.lua`. Without the bundle the theme and save and quit mappings work independently. The offline profile registers all staged plugin directories with lazy.nvim. The UI, completion, search and editing plugins start immediately. Themes are available through `:colorscheme`. Distribution presets, automatic LSP setup, package managers, external build integrations, git hooks and session persistence stay inactive. The profile uses the system Tree-sitter parsers and Lua completion matcher. Project-local configuration, modelines, swap, backup files, persistent undo, ShaDa and automatic plugin installs and updates are disabled. The clipboard picker stores at most 1,000 yanks in memory per editor process. The system clipboard is shared when a compatible provider is present.

| Keys | Action |
| --- | --- |
| Ctrl+S / Ctrl+Q | Save / quit |
| Space e | Browse the current directory |
| Space f f / Space f g | Find files / live grep |
| Space v | Session clipboard picker |
| Space b / Ctrl+A | Toggle a boolean. Ctrl+A also increments numbers. |
| - | Delete without replacing the yank register |
| s | Flash jump |
| Esc Esc | Leave terminal input mode |
| gd / K / Space c a | Definition, hover or action when an LSP client is attached |

Run `python3 editor/smoke.py "$work/root"` on a build host with Neovim 0.13 to exercise the staged plugins against disposable files before packing.
