-- Only pinned directories are loaded. Never import config from the opened project.
local root = ... .. '/plugins/'
local map = vim.keymap.set
local opts = vim.opt
vim.g.mapleader = ' '
vim.g.maplocalleader = ' '
opts.relativenumber = true
opts.smartindent = true
opts.wrap = false
opts.signcolumn = 'yes'
opts.updatetime = 200
opts.cmdheight = 1
opts.showtabline = 2
opts.list = false
opts.guicursor = 'n-v-c:block,i:ver25,r:hor20,o:hor50,a:blinkwait300-blinkon200-blinkoff150'
if (vim.env.WAYLAND_DISPLAY and vim.fn.executable('wl-copy') == 1)
    or (vim.env.DISPLAY and vim.fn.executable('xclip') == 1) then
  opts.clipboard = 'unnamedplus'
end

-- Keep the tools that require a build system, a registry, credentials, or
-- project autocmds dormant. Supplying the runtime alone is sufficient for
-- themes and for Lua modules loaded on demand.
local spec = {}
for _, name in ipairs(vim.fn.readdir(root)) do
  if name ~= 'lazy.nvim' then
    table.insert(spec, { name = name, dir = root .. name, lazy = true })
  end
end
local function start(name, setup)
  table.insert(spec, { name = name, dir = root .. name, lazy = false, config = setup })
end

start('plenary.nvim')
start('nui.nvim')
start('mini.icons', function()
  require('mini.icons').setup()
  MiniIcons.mock_nvim_web_devicons()
end)
start('snacks.nvim', function()
  require('snacks').setup({ picker = {}, explorer = {}, scroll = {enabled = false} })
end)
start('telescope.nvim', function()
  require('telescope').setup({
    defaults = { path_display = {'truncate'}, sorting_strategy = 'ascending',
                 layout_config = {prompt_position = 'top'} },
  })
end)
start('nvim-neoclip.lua', function()
  require('neoclip').setup({
    history = 1000, enable_persistent_history = false, continuous_sync = false,
    default_register = vim.o.clipboard == 'unnamedplus' and '+' or '"',
  })
  require('telescope').load_extension('neoclip')
end)
start('noice.nvim', function()
  require('noice').setup({
    cmdline = {enabled = true, view = 'cmdline_popup'},
    presets = { bottom_search = true, command_palette = true, long_message_to_split = true,
                inc_rename = false, lsp_doc_border = true },
  })
end)
start('nvim-notify', function() require('notify').setup({background_colour = '#031c10'}) end)
start('bufferline.nvim', function()
  require('bufferline').setup({options = {always_show_bufferline = true, show_buffer_icons = false}})
end)
start('which-key.nvim', function() require('which-key').setup() end)
start('mini.ai', function() require('mini.ai').setup() end)
start('mini.pairs', function() require('mini.pairs').setup() end)
start('flash.nvim', function() require('flash').setup() end)
start('friendly-snippets')
start('blink.cmp', function()
  require('blink.cmp').setup({
    fuzzy = {implementation = 'lua', prebuilt_binaries = {download = false}},
    sources = {default = {'buffer','path','snippets'}},
    keymap = {preset = 'default'},
  })
end)
-- Use the distribution's matching parser set, with no updater or builds.
vim.api.nvim_create_autocmd('FileType', {
  pattern = {'lua','vim','query','markdown','c'},
  callback = function(ev) pcall(vim.treesitter.start,ev.buf) end,
})
for _, entry in ipairs(spec) do
  if entry.lazy and vim.fn.isdirectory(entry.dir .. '/colors') == 1 then
    entry.lazy = false
  end
end
vim.opt.rtp:prepend(root .. 'lazy.nvim')
require('lazy').setup({
  spec = spec, root = root, local_spec = false,
  install = {missing = false}, checker = {enabled = false},
  change_detection = {enabled = false}, pkg = {enabled = false}, rocks = {enabled = false},
  readme = {enabled = false},
  performance = {rtp = {disabled_plugins = {'gzip','tarPlugin','zipPlugin','tutor','tohtml'}}},
})

local function directory()
  return vim.fn.expand('%:p:h')
end
map('n','<leader>e',function() Snacks.explorer({cwd=directory()}) end,{desc='File tree'})
map('n','<leader>ff',function() require('telescope.builtin').find_files({cwd=directory()}) end,{desc='Find files'})
map('n','<leader>fg',function() require('telescope.builtin').live_grep({cwd=directory()}) end,{desc='Live grep'})
map('n','<leader>v',function() require('telescope').extensions.neoclip.default() end,{desc='Clipboard history'})
map('n','gd',vim.lsp.buf.definition,{desc='Go to definition'})
map('n','K',vim.lsp.buf.hover,{desc='Hover'})
map('n','<leader>ca',vim.lsp.buf.code_action,{desc='Code action'})
map('t','<Esc><Esc>',[[<C-\><C-n>]],{desc='Exit terminal mode'})
map({'n','x'},'-','"_d',{desc='Delete without yanking'})
map({'n','x','o'},'s',function() require('flash').jump() end,{desc='Flash jump'})
local function toggle()
  local line = vim.api.nvim_get_current_line()
  local col = vim.api.nvim_win_get_cursor(0)[2] + 1
  for start,word,stop in line:gmatch('()([%w_]+)()') do
    if start <= col and col < stop then
      local new = ({['true']='false',['false']='true'})[word:lower()]
      if not new then return false end
      if word == word:upper() then new = new:upper()
      elseif word:match('^%u') then new = new:gsub('^.',string.upper) end
      vim.api.nvim_set_current_line(line:sub(1,start-1)..new..line:sub(stop))
      return true
    end
  end
  return false
end
map('n','<leader>b',toggle,{desc='Toggle boolean'})
map('n','<C-a>',function()
  if not toggle() then vim.cmd.normal({args={vim.api.nvim_replace_termcodes('<C-a>',true,false,true)},bang=true}) end
end,{desc='Toggle boolean or increment'})
