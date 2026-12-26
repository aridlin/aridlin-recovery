#!/bin/bash
# Output directory, Linux PyQt venv interpreter, standalone Windows Python, Windows wheels directory.
set -euo pipefail
out=$(realpath -m "$1")
win=$(realpath "$3")
wheels=$(realpath "$4")
set -- "$out" "$(realpath -s "$2")"
cd "$(dirname "$0")/.."
stage=$(mktemp -d)
trap 'rm -rf -- "$stage"' EXIT
base=Aridlin-Desktop
dst="$stage/$base"
mkdir -p "$out" "$dst"/{live,desktop,art,licenses}
cp desktop/{app.py,backend.py,titlebar.py,collect.ps1} "$dst/desktop/"
cp desktop/README.md "$dst/"
cp live/{accountview,diagnosis,dumbass,fields,globe,healthview,instruments,journal,journalview,ntfs_ui,pressdialog,results,topology,workspace,probes}.py live/globe*.bin "$dst/live/"
cp art/{*.ttf,*.png,*.svg,*.txt} "$dst/art/"
cp /usr/share/licenses/spdx/GPL-3.0-only.txt "$dst/licenses/"
cp "$wheels"/PyQt6_Qt6-*.dist-info/LICENSE "$dst/licenses/Qt-LGPL-3.0.txt"
cp -r "$wheels"/*sip*.dist-info/licenses "$dst/licenses/SIP"
cp "$win/LICENSE.txt" "$dst/licenses/Python.txt"
x86_64-w64-mingw32-gcc desktop/launcher.c -municode -mwindows -Os -s -o "$dst/Aridlin.exe"
rt="$dst/runtime"
qt="$rt/Lib/site-packages/PyQt6"
mkdir -p "$rt/DLLs" "$qt"/Qt6/{bin,plugins/{platforms,imageformats}}
cp "$win"/{pythonw.exe,python*.dll,vcruntime*.dll} "$rt/"
cp "$win"/DLLs/*.{pyd,dll} "$rt/DLLs/"
tar -C "$win/Lib" --exclude=site-packages --exclude=__pycache__ --exclude=test --exclude=ensurepip -cf - . | tar -C "$rt/Lib" -xf -
cp "$wheels"/PyQt6/{__init__.py,QtCore.pyd,QtGui.pyd,QtWidgets.pyd,sip*.pyd} "$qt/"
cp "$wheels"/PyQt6/Qt6/bin/{Qt6Core,Qt6Widgets,Qt6Gui,Qt6Svg,msvcp*,vcruntime*,concrt*}.dll "$qt/Qt6/bin/"
cp "$wheels"/PyQt6/Qt6/plugins/platforms/qwindows.dll "$qt/Qt6/plugins/platforms/"
cp "$wheels"/PyQt6/Qt6/plugins/imageformats/qsvg.dll "$qt/Qt6/plugins/imageformats/"
(cd "$stage"; zip -q -r win.zip "$base"; mv win.zip "$out/$base-Windows-x64.zip")
mv "$rt" "$stage/windows"
mv "$dst/Aridlin.exe" "$stage/"
mv "$dst/licenses" "$stage/windows-licenses"
cp desktop/Aridlin "$dst/"
source tools/qt-runtime.sh
tar -C "$stage" -czf "$out/$base-Linux-x86_64.tar.gz" "$base"
(cd "$out"; sha256sum "$base-Windows-x64.zip" "$base-Linux-x86_64.tar.gz" > SHA256SUMS)
