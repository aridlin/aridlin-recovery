#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")"
sdk="$(dotnet --list-sdks | tail -1 | cut -d' ' -f1)"
DOTNET_NOLOGO=1 dotnet "/usr/share/dotnet/sdk/$sdk/Roslyn/bincore/csc.dll" \
    -nostdlib -noconfig -nologo -deterministic -warnaserror -optimize+ \
    -lib:/usr/lib/mono/4.7.2-api -r:mscorlib.dll,System.dll,System.Core.dll,System.Drawing.dll,System.Management.dll,System.Windows.Forms.dll \
    -resource:../../art/press_mast.png,press_mast.png -win32manifest:Writer.manifest -target:winexe -platform:x64 \
    -out:Aridlin-Writer.exe Image.cs USB.cs Writer.cs ../../dither-press/Press.cs
