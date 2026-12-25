#!/bin/bash
set -euo pipefail
out=$(realpath -m "${1:-output}")
mkdir -p "$out"
cd "$(dirname "$0")"
stage=$(mktemp -d)
trap 'rm -rf -- "$stage"' EXIT
base=Aridlin-USB-Linux
mkdir -p "$stage/$base/art"
cp writer.py worker.py Aridlin-USB README.md ../../live/{instruments,pressdialog,dumbass,fields}.py "$stage/$base/"
cp ../../art/{press_*.png,*.ttf,*OFL.txt} "$stage/$base/art/"
tar -C "$stage" -czf "$out/$base.tar.gz" "$base"
(cd "$out" && sha256sum "$base.tar.gz" > "$base.tar.gz.sha256")
printf '%s\n' "$out/$base.tar.gz"
