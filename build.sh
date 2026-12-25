#!/usr/bin/env bash
# Build in an empty directory, outside the source tree. No loop devices or root required.
set -euo pipefail
export PYTHONDONTWRITEBYTECODE=1
unset PYTHONOPTIMIZE
if (( $# != 1 )); then
    echo 'Usage: ./build.sh EMPTY_BUILD_DIRECTORY' >&2
    exit 2
fi
mkdir -p -- "$1"
work=$(realpath -- "$1")
if [[ -n $(find "$work" -mindepth 1 -maxdepth 1 -print -quit) ]]; then
    echo 'Use a new empty directory. Existing data will not be included.' >&2
    exit 2
fi
if [[ -n ${ARID_WINDOWS_ISO:-} ]]; then
    command -v 7z >/dev/null || { echo 'Install 7zip to include Windows Recovery.' >&2; exit 1; }
    ARID_WINDOWS_ISO=$(realpath -- "$ARID_WINDOWS_ISO")
fi
cd "$(dirname "$0")"
if [[ $work == "$PWD" || $work == "$PWD/"* ]]; then
    echo 'Choose a build directory outside the checkout.' >&2
    exit 2
fi
for cmd in bsdtar cpio curl depmod dotnet fsck.fat git glib-compile-schemas gpg gpgv \
           gtk-update-icon-cache limine mattrib mcopy mkfs.fat mksquashfs modprobe \
           mtype pacman python3 readelf systemd-hwdb update-desktop-database \
           update-mime-database unsquashfs xorriso zstd; do
    command -v "$cmd" >/dev/null || { echo "Missing command: $cmd" >&2; exit 1; }
done
python3 -c 'import hashlib, requests, yaml; assert hasattr(hashlib, "file_digest"), "Python 3.11+ required"'
mkdir "$work/static"
# Only deliberate, user-provided add-on folders are staged.
for folder in gamelinux kalwerlinux static; do
    if [[ -d payloads/$folder ]]; then
        if [[ -n $(find "payloads/$folder" -type l -print -quit) || -L payloads/$folder ]]; then
            echo "Remove symlinks from payloads/$folder first." >&2
            exit 1
        fi
        mkdir -p "$work/$folder"
        cp -R "payloads/$folder/." "$work/$folder/"
    fi
done
if [[ -n ${ARID_WINDOWS_ISO:-} ]]; then
    python3 tools/winre.py "$ARID_WINDOWS_ISO" "$work/winre"
fi
bash windows/build.sh
python3 windows/apps/fetch.py "$work/static"
bash windows/apps/build.sh "$work/static"
python3 tools/fetch.py "$work"
bash tools/desktop.sh "$work"
bash tools/base.sh "$work"
python3 tools/ram.py "$work"
bash tools/pack.sh "$work"
python3 tools/verify.py "$work"
printf 'Verified %s/Aridlin-Recovery-x86_64.iso\n' "$work"
