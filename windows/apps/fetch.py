#!/usr/bin/env python3
"""Stage unmodified Windows installers and their provenance for offline use."""
import argparse, concurrent.futures, hashlib, json, os, re, tempfile
from pathlib import Path
from urllib.parse import unquote, urlsplit
import requests, yaml

here = Path(__file__).resolve().parent
parser = argparse.ArgumentParser(description=__doc__)
parser.add_argument("volume", type=Path)
parser.add_argument("--offline", action="store_true", help="Check locally cached files only")
args = parser.parse_args()
out = args.volume / "Packages"
out.mkdir(parents=True, exist_ok=True)
manifest = json.loads((here / "packages.json").read_text())

def read_url(url):
    r = requests.get(url, timeout=(15, 60), stream=True)
    r.raise_for_status()
    if any(urlsplit(a.url).scheme != "https" for a in [*r.history, r]):
        raise ValueError(f"Insecure redirect for {url}")
    return r

def validate(app):
    sha, url = app["sha256"], app["url"]
    file = unquote(urlsplit(url).path.split("/")[-1])
    if not re.fullmatch(r"[a-zA-Z0-9 ._+-]+\.exe", file) or not re.fullmatch(r"[0-9a-f]{64}", sha):
        raise ValueError(file)
    target = out / file
    if not args.offline:
        with read_url(app["manifest"]) as r:
            m = yaml.safe_load(r.content)
        if str(m["PackageVersion"]) != app["version"] or m["PackageIdentifier"] != app["id"] or not any(
                i["Architecture"] == "x64" and i["InstallerSha256"].lower() == sha and i["InstallerUrl"] == url
                for i in m["Installers"]):
            raise ValueError(f"Microsoft WinGet manifest mismatch for {file}")
        if not target.exists():
            with tempfile.TemporaryDirectory(dir=out) as folder:
                part = Path(folder) / file
                digest = hashlib.sha256()
                with read_url(app.get("mirror",url)) as r, part.open('xb') as f:
                    for block in r.iter_content(2**19):
                        f.write(block)
                        digest.update(block)
                if digest.hexdigest() != sha:
                    raise ValueError(f"Download hash mismatch for {file}")
                os.replace(part, target)
    with target.open('rb') as f:
        if hashlib.file_digest(f, 'sha256').hexdigest() != sha:
            raise ValueError(f"File hash mismatch for {file}")
    size = target.stat().st_size
    print(f"{file}  {size:,} bytes  SHA-256 verified", flush=True)
    return app | dict(filename=file, size=size)

with concurrent.futures.ThreadPoolExecutor(4) as pool:
    apps = list(pool.map(validate, manifest))
(out / 'manifest.json').write_text(json.dumps(apps, indent=2)+'\n')
(out / 'SHA256SUMS').write_text(''.join(f"{a['sha256']}  {a['filename']}\n" for a in apps))
print("Verified",sum(a["size"] for a in apps),"bytes")
