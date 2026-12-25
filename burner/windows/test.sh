#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")"
work=$(mktemp -d)
trap 'rm -f -- "$work/WriterTest.exe"; rmdir -- "$work"' EXIT
mcs -sdk:4.7.2 -warnaserror -out:"$work/WriterTest.exe" Image.cs WriterTest.cs
mono "$work/WriterTest.exe" "$@"
