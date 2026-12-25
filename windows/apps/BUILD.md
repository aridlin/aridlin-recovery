# Rebuilding the Windows program picker

Use Linux with a .NET SDK, the Mono .NET Framework 4.7.2 reference assemblies,
Python 3.11+, Requests and PyYAML. The build references the Aridlin masthead in
the parent directory. From this directory, choose a staging folder on disk.

```sh
python3 fetch.py /path/to/volume
./build.sh /path/to/volume
```

The first command downloads the six original Windows installers. Each exact
URL and SHA-256 must match a version-pinned installer in the [Microsoft
WinGet repository](https://github.com/microsoft/winget-pkgs/tree/0a1df1b2a5a96ea8051ddbdb58cab57220639e71).
The VLC package comes from the FAU VideoLAN mirror with the same digest.
Any existing mismatched file stops the build. Existing files are never
overwritten by the downloader. Use a fresh directory to refresh the set.

For a rebuild from the staged packages, run just the second command. It
checks all local files, derives catalog.tsv from packages.json, compiles the
catalog into Install.exe and copies the binary and notices to the volume.
Add the Rookfall and Kalwer files in portable.json to the volume before
building to include shortcuts. A changed binary requires a reviewed hash
update. The launcher checks its embedded catalog on launch of each file.

The package provenance, source URLs and license references are in
Packages/manifest.json. Each license is in Packages/Licenses. Check the
[current Firefox release](https://product-details.mozilla.org/1.0/firefox_versions.json)
and [distribution terms](https://www.mozilla.org/en-US/foundation/trademarks/distribution-policy/)
before sharing a new build.

To update the package set, inspect the x64 installer records at a newer
Microsoft WinGet commit and review corresponding hashes, URLs and version
numbers in packages.json. Review the publishers' license notices and quiet
switches before rebuilding. Firefox uses the
[official full installer switches](https://source.firefox.dev/docs/browser/installer/windows/installer/FullConfig.html).
VLC, Everything and Notepad++ use the
[NSIS quiet flag](https://nsis.sourceforge.io/Docs/Chapter3.html).
The 7-Zip and SumatraPDF switches follow their pinned WinGet entries.

The application uses a standard asInvoker manifest. The default action opens
each normal installer. Quiet mode is off until explicitly selected and still
uses UAC for machine-wide changes. The picker waits for each process, stops
on a nonzero exit, and never kills a running installer.
