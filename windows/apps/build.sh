#!/usr/bin/env bash
# Build the Windows picker with an immutable manifest embedded in the EXE.
set -euo pipefail
volume="$(realpath "${1:?Usage: build.sh VOLUME}")"
cd "$(dirname "$0")"
python3 fetch.py "$volume" --offline
python3 - "$volume" <<'PY'
import sys,pathlib,hashlib,json
volume=pathlib.Path(sys.argv[1])
apps=json.loads((volume/'Packages/manifest.json').read_text())
data=[[a["name"],a["description"],a["version"],a["size"],a["sha256"],"Packages/"+a["filename"]] for a in apps]
shortcuts=json.loads(pathlib.Path("portable.json").read_text())
for app in shortcuts:
    path=volume/app["filename"]
    if path.exists():
        with path.open('rb') as f:
            if hashlib.file_digest(f,'sha256').hexdigest()!=app["sha256"]: raise ValueError(f"{path} mismatch")
        data.append([app["name"],"Portable",app["version"],path.stat().st_size,app["sha256"],app["filename"]])
pathlib.Path("catalog.tsv").write_text("".join("\t".join(map(str,row))+"\n" for row in data))
PY
sdk="$(dotnet --list-sdks | tail -1 | cut -d' ' -f1)"
DOTNET_NOLOGO=1 dotnet "/usr/share/dotnet/sdk/$sdk/Roslyn/bincore/csc.dll" \
    -nostdlib -noconfig -nologo -deterministic -warnaserror -optimize+ \
    -lib:/usr/lib/mono/4.7.2-api -r:mscorlib.dll,System.dll,System.Core.dll,System.Drawing.dll,System.Windows.Forms.dll \
    -resource:../press_mast.png,press_mast.png -resource:catalog.tsv,catalog.tsv \
    -win32manifest:Install.manifest -target:winexe -platform:x64 \
    -out:Install.exe Bundle.cs Picker.cs OnlinePicker.cs ../../dither-press/Press.cs
cp Install.exe "$volume/"
mkdir -p "$volume/Packages/Licenses"
cp licenses/*.txt "$volume/Packages/Licenses/"
cp README.txt "$volume/Packages/"
