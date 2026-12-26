local root = vim.env.ARID_FILES_ROOT
vim.g.arid_editor = root .. '/explorer/plugins'
dofile(root .. '/live/press.lua')
vim.opt.mouse = 'a'
vim.opt.confirm = true
vim.opt.title = false
vim.opt.ruler = true
vim.opt.shortmess:append('I')
vim.g.mapleader = ' '
local plugins = vim.env.ARID_FILES_PLUGINS
for _, name in ipairs({'mini.pairs', 'mini.ai', 'flash.nvim'}) do
  vim.opt.runtimepath:prepend(plugins .. '/' .. name)
end
local pairs_ok, pairs_plugin = pcall(require, 'mini.pairs')
if pairs_ok then pairs_plugin.setup() end
local ai_ok, ai = pcall(require, 'mini.ai')
if ai_ok then ai.setup() end
local flash_ok, flash = pcall(require, 'flash')
if flash_ok then
  flash.setup({modes = {search = {enabled = false}, char = {enabled = false}}})
  vim.keymap.set({'n','x','o'}, '<leader>j', function() flash.jump() end)
end
vim.keymap.set({'n','i'}, '<C-q>', '<Cmd>confirm qall<CR>')
