"""Resolve a fresh Arch root without installing anything on the build host."""
import base64, concurrent.futures, hashlib, subprocess, sys
from pathlib import Path
from urllib.parse import urlsplit
import requests
work = Path(sys.argv[1]).resolve()
for name in ['db/sync', 'packages', 'root','iso','ram']:
    (work/name).mkdir(parents=True,exist_ok=True)
for repo in ['core','extra']:
    dst=work/f'db/sync/{repo}.db'
    if not dst.exists():
        r=requests.get(f'https://geo.mirror.pkgbuild.com/{repo}/os/x86_64/{repo}.db',timeout=40)
        r.raise_for_status()
        dst.write_bytes(r.content)
targets=subprocess.check_output(['pacman','--config','tools/pacman.conf','--dbpath',work/'db','-Sp','--print-format','%n %s %h %g %l',*Path('tools/packages').read_text().split()],text=True)
(work/'targets').write_text(targets)
denied=set(Path('/usr/share/pacman/keyrings/archlinux-revoked').read_text().split())
with (work/'archlinux.gpg').open('wb') as keyring:
    subprocess.run(['gpg','--dearmor'],input=Path('/usr/share/pacman/keyrings/archlinux.gpg').read_bytes(),stdout=keyring,check=True)
def get(line):
    name,size,sha,sig,url=line.split()
    filename=Path(urlsplit(url).path)
    dest=filename if url.startswith('file:///var/cache/pacman/pkg/') else work/'packages'/filename.name
    if not dest.exists():
        assert url.startswith('https://geo.mirror.pkgbuild.com/')
        subprocess.run(['curl','-fsSL','--retry','4','--max-time','360',url,'-o',str(dest)+'.part'],check=True)
        Path(str(dest)+'.part').rename(dest)
    with dest.open('rb') as f:
        if hashlib.file_digest(f,'sha256').hexdigest()!=sha: raise ValueError(f'Bad checksum {name}')
    check=subprocess.run(['gpgv','--keyring',work/'archlinux.gpg','--status-fd=1','-',dest],input=base64.b64decode(sig),capture_output=True)
    records=[l.split() for l in check.stdout.decode().splitlines() if ' VALIDSIG ' in l]
    if check.returncode or not records or any(r[2] in denied or r[-1] in denied for r in records):
        raise ValueError(f'Bad or revoked signature {name}: {check.stderr.decode()}')
    return dest
with concurrent.futures.ThreadPoolExecutor(7) as pool:
    files=list(pool.map(get,targets.splitlines()))
print('Verified',len(files),'package hashes and signatures',flush=True)
(work/'files').write_text(''.join(f'{f}\n' for f in files))
# Keep runtime dotfiles. In particular Ghostty and Zsh both require them.
exclude = ['.BUILDINFO','.PKGINFO','.MTREE','.INSTALL','.CHANGELOG',
           'usr/share/man','usr/share/doc','usr/share/gtk-doc','usr/include',
           'usr/share/i18n','usr/share/info']
for dest in files:
    subprocess.run(['bsdtar','-xp','--no-same-owner','--no-xattrs',
                    *('--exclude='+path for path in exclude),
                    '-f',dest,'-C',work/'root'],check=True)
print('Extracted',flush=True)
