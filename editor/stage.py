"""Stage pinned editor runtimes in an isolated Linux root, never the build host."""
import argparse
import os
from pathlib import Path
import re
import shutil
import subprocess as sp
import tempfile

HERE = Path(__file__).resolve().parent
RUNTIME = set('after autoload colors compiler data doc ftdetect ftplugin indent lua lsp '
              'manifest package.json plugin queries runtime snippets syntax'.split())


def git(repo, *args, **kwargs):
    env = dict(os.environ, GIT_TERMINAL_PROMPT='0', GIT_NO_REPLACE_OBJECTS='1',
               GIT_NO_LAZY_FETCH='1', GIT_OPTIONAL_LOCKS='0')
    return sp.check_output(['git', '-C', repo, *args], env=env, **kwargs)


def stage_one(repo, dest, revision, license_file):
    # Read individual committed blobs. Worktree changes, ignored artifacts,
    # checkout filters, symlinks, submodules and .git never enter the image.
    if git(repo, 'cat-file', '-t', revision).strip() != b'commit':
        raise ValueError(f'Invalid revision for {dest.name}')
    entries = []
    for row in git(repo, 'ls-tree', '-rz', revision).split(b'\0'):
        if not row:
            continue
        meta, name = row.split(b'\t', 1)
        path = Path(name.decode())
        if path.parts[0] not in RUNTIME | {license_file}:
            continue
        mode, kind, oid = meta.split()
        if path.is_absolute() or '..' in path.parts or '.git' in path.parts or mode not in (b'100644', b'100755'):
            raise ValueError(f'Unsupported entry {path}')
        entries.append((path, oid))
    data = git(repo, 'cat-file', '--batch', input=b''.join(oid+b'\n' for _,oid in entries))
    pos = 0
    for path, oid in entries:
        end = data.index(b'\n', pos)
        blob, kind, size = data[pos:end].split()
        if blob != oid or kind != b'blob':
            raise ValueError(f'Invalid object for {path}')
        pos = end+1
        file = dest/path
        file.parent.mkdir(parents=True, exist_ok=True)
        file.write_bytes(data[pos:pos+int(size)])
        pos += int(size)+1
    if not entries or pos != len(data):
        raise ValueError(f'Incomplete runtime for {dest.name}')
    if license_file != 'personal-only' and not (dest/license_file).is_file():
        raise ValueError(f'Missing license for {dest.name}')


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('root',type=Path,help='isolated image root')
    parser.add_argument('--local',type=Path,help='offline directory of existing Git checkouts')
    parser.add_argument('--personal-themes',action='store_true',
                        help='include two unlicensed themes from local checkouts for personal use only')
    args = parser.parse_args()
    root = args.root.resolve(strict=True)
    if root == Path('/') or (root/'opt').is_symlink():
        parser.error('Use a separate image build root.')
    if args.personal_themes and not args.local:
        parser.error('--personal-themes requires --local')
    target = root/'opt/arid-editor'
    target.parent.mkdir(exist_ok=True)
    lock = (HERE/'plugins.lock').read_text().splitlines()
    with tempfile.TemporaryDirectory(dir=target.parent) as tmp:
        bundle = Path(tmp)/'bundle'
        staged = []
        for record in lock:
            if not record or record.startswith('#'):
                continue
            name, project, commit, license_file = record.split()
            if not re.fullmatch(r'[A-Za-z0-9][\w.-]*',name) or not re.fullmatch(r'[\w.-]+/[\w.-]+',project) or not re.fullmatch(r'[0-9a-f]{40}',commit):
                raise ValueError('Malformed editor lock entry')
            if license_file == 'personal-only' and not args.personal_themes:
                continue
            url = f'https://github.com/{project}.git'
            if args.local:
                repo = args.local/name
                if git(repo,'remote','get-url','origin').decode().strip().removesuffix('.git') != url[:-4]:
                    raise ValueError(f'Unexpected origin for {name}')
            else:
                repo = Path(tmp)/name
                repo.mkdir()
                git(repo,'init','-q','--bare')
                git(repo,'fetch','--no-tags','--depth=1',url,commit)
            stage_one(repo, bundle/'plugins'/name, commit, license_file)
            staged.append(record)
        (bundle/'plugins.lock').write_text('\n'.join(staged)+'\n')
        shutil.copyfile(HERE/'offline.lua', bundle/'offline.lua')
        if target.exists():
            if not (target/'plugins.lock').is_file() or target.is_symlink():
                raise ValueError(f'Refusing to overwrite unknown path {target}')
            target.rename(Path(tmp)/'old')
        bundle.rename(target)
    print(f'Staged {len(staged)} pinned editor plugins in {target}')


if __name__ == '__main__':
    main()
