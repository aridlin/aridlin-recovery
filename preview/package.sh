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
cp live/{accountview,appcatalog,appview,bootfiles,bootview,checkview,diagnosis,healthview,journal,journalview,memorytest,dumbass,fields,fileview,globe,guide,instruments,ntfs_ui,platters,pressdialog,pressmenu,results,rescueview,rescuemap,statusviews,topology,volumes,workspace}.py live/globe*.bin "$dst/live/"
cp art/{*.ttf,*.png,*.svg,*.txt} "$dst/art/"

archive() {
    tar -C "$stage" -czf "$out/$1.tar.gz" "$base"
    (cd "$out"; sha256sum "$1.tar.gz" > "$1.tar.gz.sha256")
}
archive Aridlin-Preview-Linux-source
if [[ $# == 1 ]]; then exit 0; fi

source tools/qt-runtime.sh
archive Aridlin-Preview-Linux-x86_64
