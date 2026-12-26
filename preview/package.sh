#!/bin/bash
# Linux preview. Only shared presentation modules enter the archive.
set -euo pipefail
out=$(realpath -m "$1")
mkdir -p "$out"
cd "$(dirname "$0")/.."
stage=$(mktemp -d)
trap 'rm -rf -- "$stage"' EXIT
base=Aridlin-Preview
dst="$stage/$base"
mkdir -p "$dst"/{preview,live,art}
cp preview/{Aridlin-Preview,README.md} "$dst/"
cp preview/{preview,browser,session,shell,samples,imaging}.py "$dst/preview/"
cp live/{accountview,appcatalog,appview,bootfiles,bootview,checkview,diagnosis,healthview,journal,journalview,memorytest,dumbass,fields,fileview,globe,guide,instruments,ntfs_ui,platters,pressdialog,pressmenu,results,rescueview,rescuemap,statusviews,topology,volumes,workspace}.py live/globe.bin "$dst/live/"
cp art/{*.ttf,*.png,*.svg,*.txt} "$dst/art/"

archive() {
    tar -C "$stage" -czf "$out/$1.tar.gz" "$base"
    (cd "$out"; sha256sum "$1.tar.gz" > "$1.tar.gz.sha256")
}
archive Aridlin-Preview-Linux-source
if [[ $# == 1 ]]; then exit 0; fi

# Use a clean, relocatable CPython standalone installation and a wheel-only
# venv. Keep Qt's libraries separate and use the desktop's X11/Wayland stack.
py=$(realpath "$2")
prefix=$("$py" -I -c 'import sys; assert sys.version_info[:2]==(3,12); print(sys.base_prefix)')
site=$("$2" -I -c 'import sysconfig; print(sysconfig.get_path("platlib"))')
qt="$site/PyQt6"
runtime="$dst/runtime"
lib="$runtime/lib/python3.12"
bindings="$lib/site-packages/PyQt6"
mkdir -p "$runtime/bin" "$lib" "$bindings"/Qt6/{lib,plugins/platforms,plugins/imageformats} "$dst/licenses"
cp "$py" "$runtime/bin/python3.12"
tar -C "$prefix/lib/python3.12" --exclude=site-packages --exclude=__pycache__ --exclude='*.pyc' \
    --exclude="_sysconfigdata*.py" --exclude=ensurepip --exclude=idlelib --exclude='config-*' -cf - . | tar -C "$lib" -xf -
cp "$qt"/{__init__.py,QtCore.abi3.so,QtGui.abi3.so,QtWidgets.abi3.so,sip.*.so} "$bindings/"
cp "$qt"/Qt6/lib/libQt6{Core,Gui,Widgets,DBus,Network,OpenGL,Svg,WaylandClient,WaylandEglClientHwIntegration,WlShellIntegration,XcbQpa}.so.6 \
   "$qt"/Qt6/lib/libicu*.so.73 "$bindings/Qt6/lib/"
cp "$qt"/Qt6/plugins/platforms/libq{wayland-egl,wayland-generic,xcb,offscreen}.so "$bindings/Qt6/plugins/platforms/"
cp "$qt"/Qt6/plugins/imageformats/libqsvg.so "$bindings/Qt6/plugins/imageformats/"
cp -r "$qt"/Qt6/plugins/{wayland-*,xcbglintegrations,platforminputcontexts} "$bindings/Qt6/plugins/"
cp /usr/share/licenses/icu/LICENSE "$dst/licenses/ICU.txt"
cp /usr/share/licenses/spdx/GPL-3.0-only.txt "$dst/licenses/"
cp "$site"/PyQt6_Qt6-*.dist-info/LICENSE "$dst/licenses/Qt-LGPL-3.0.txt"
cp -r "$site"/*sip*.dist-info/licenses "$dst/licenses/SIP"
cp "$lib/LICENSE.txt" "$dst/licenses/Python.txt"
archive Aridlin-Preview-Linux-x86_64
