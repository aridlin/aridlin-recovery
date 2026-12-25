-- Recovery editing must not write swap files or trust instructions in a file.
vim.opt.exrc = false
vim.opt.swapfile = false
vim.opt.backup = false
vim.opt.writebackup = false
vim.opt.undofile = false
vim.opt.shadafile = 'NONE'
vim.opt.termguicolors = true
vim.opt.number = true
vim.opt.cursorline = true
vim.opt.modeline = false
vim.opt.laststatus = 2
vim.opt.statusline = '  ARIDLIN  /  %t %m%r %= %l:%c   %p%%  '
vim.opt.showmode = true
vim.opt.expandtab = true
vim.opt.shiftwidth = 4
vim.opt.tabstop = 4
vim.cmd('syntax enable')
local bundle = vim.g.arid_editor or '/opt/arid-editor'
if vim.fn.filereadable(bundle .. '/offline.lua') == 1 then
  assert(loadfile(bundle .. '/offline.lua'))(bundle)
end
local ink = '#031c10'
local paper = '#f4f1d9'
local accent = '#86ee76'
local function paint(name, fg, bg, bold)
  vim.api.nvim_set_hl(0, name, {fg=fg, bg=bg, bold=bold})
end
paint('Normal',paper,ink)
paint('CursorLine',nil,'#092c1a')
paint('LineNr','#82ad91',ink)
paint('CursorLineNr',accent,ink,true)
paint('StatusLine',ink,accent,true)
paint('Visual',paper,'#216c41')
paint('Comment','#abcbab')
paint('Statement',accent,nil,true)
paint('String','#b3e4cf')
paint('NonText','#216c41')
paint('ModeMsg',accent)
paint('NormalFloat',paper,'#092c1a')
paint('FloatBorder',accent,'#092c1a')
paint('Pmenu',paper,'#092c1a')
paint('PmenuSel',ink,accent,true)
paint('BufferLineBufferSelected',ink,accent,true)
paint('BufferLineFill',paper,ink)
paint('TelescopeBorder',accent,ink)
paint('NoiceCmdlinePopupBorder',accent,'#092c1a')
paint('WhichKey',accent)
vim.keymap.set({'n','i'},'<C-s>','<Cmd>write<CR>')
vim.keymap.set({'n','i'},'<C-q>','<Cmd>quit<CR>')
