# Offline account recovery development

The live console currently packages the read-only registry and local
Administrators readers, accessibility reference comparison, read-only mount
checks and session auditing. Experimental account enable/disable, local
Administrators membership, backup and rollback are connected through a guarded
write path. It refuses hibernated or dirty volumes and requires a separate
persistent backup. Do not use it on an important Windows installation until
the test VM has validated its write, restart and rollback behavior.

The password prototype clears the password; it does not recover the old one
or establish a new one. On one disposable Windows 11 VM, a local standard
account reached the desktop after its password was cleared offline. That test
does not validate other Windows versions or the live integration. An offline reset can make EFS files, certificates and
saved credentials inaccessible. A protected or dirty volume, unsupported hive
layout, or unverified backup must stop a write. Registry transaction logs,
NTFS metadata and power-loss recovery need explicit testing.

Integrity comparison checks equality against a user-supplied reference. It
does not authenticate that reference or establish that it matches the target
Windows build. Restoration must not be enabled without those checks and a
verified independent backup.

Run the isolated tests with `python3 -m unittest discover -s tests -v`. The
optional group planner requires the `hivex` Python binding; it writes only a new
candidate hive, never the source. Its sample-hive checks do not prove Windows
compatibility. Source references for on-disk layouts are in the module headers.
