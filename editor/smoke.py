"""Offline smoke test for an installed Recovery editor bundle."""
from pathlib import Path
import os
import subprocess as sp
import sys
import tempfile

bundle = Path(sys.argv[1]).resolve()/'opt/arid-editor'
theme = Path(__file__).resolve().parents[1]/'live/press.lua'
count = len((bundle/'plugins.lock').read_text().splitlines())
with tempfile.TemporaryDirectory() as work:
    root = Path(work)
    doc = root/'documents'
    doc.mkdir()
    for name in ('.nvim.lua', '.lazy.lua'):
        (doc/name).write_text('vim.g.project_config_loaded = true')
    text = doc/'note.txt'
    text.write_text('true 123\nvim: set ts=8:\n')
    env = dict(PATH=os.environ['PATH'], HOME=work, BUNDLE=str(bundle), COUNT=str(count))
    probe = root/'probe.lua'
    probe.write_text("""
local function probe()
  assert(require('lazy').stats().count == tonumber(vim.env.COUNT))
  for _, name in ipairs({'blink.cmp','telescope','neoclip','bufferline','noice','snacks'}) do
    assert(package.loaded[name], name)
  end
  assert(not vim.g.project_config_loaded)
  assert(not vim.o.modeline and not vim.o.exrc and vim.o.tabstop == 4)
  assert(not vim.o.swapfile and not vim.o.backup and not vim.o.writebackup and not vim.o.undofile)
  assert(vim.o.shadafile == 'NONE')
  for _, key in ipairs({' e',' ff',' fg',' v',' b','<C-s>','<C-q>'}) do
    assert(vim.fn.maparg(key,'n') ~= '', key)
  end
  vim.api.nvim_win_set_cursor(0,{1,0})
  vim.fn.maparg(' b','n',false,true).callback()
  vim.api.nvim_win_set_cursor(0,{1,6})
  vim.fn.maparg('<C-a>','n',false,true).callback()
  assert(vim.fn.getline(1) == 'false 124', vim.fn.getline(1))
  assert(vim.v.errmsg == '', vim.v.errmsg)
  vim.cmd.write()
end
local ok, failure = pcall(probe)
if not ok then
  print(failure)
  vim.cmd('cquit')
end
vim.cmd('qa!')
""")
    sp.run(['nvim','--headless','-u',theme,'-i','NONE','-n',
            '--cmd','let g:arid_editor=$BUNDLE', f'+luafile {probe}', '--',text],
           env=env, cwd=doc, timeout=20, check=True)
    if text.read_text() != 'false 124\nvim: set ts=8:\n' or len(list(doc.iterdir())) != 3:
        raise ValueError('Unexpected writes in test directory')
print(f'Offline editor passed with {count} plugins')
