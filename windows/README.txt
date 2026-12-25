ARIDLIN RECOVERY  /  WINDOWS

Sign in to the Windows installation you administer. Open Recovery.exe on
the recovery media or mount the ISO in Explorer. Windows asks for normal
administrator approval. This unsigned WinForms application targets x64
Windows 10 and 11 with .NET Framework 4.7.2 or newer. It needs no installer.

Disk check
  Select a local drive by letter and label. Run read-only CHKDSK to inspect
  NTFS, FAT or exFAT. The results appear when the check finishes. An active
  volume may report transient errors. If the device is failing, make an
  image before running diagnostics or repairs.

  Check on restart asks Windows to check a fixed NTFS volume at the next
  startup. Windows runs CHKDSK if the volume is marked dirty. A repair can
  modify files. Back up important data first. Restart separately.

Local accounts
  Select an enabled local user. Built-in, linked Microsoft, domain and
  disabled accounts are excluded. Reset password replaces a local password.
  The user may lose access to EFS files, certificates and saved passwords.
  When the old password is available, prefer Change a password from
  Ctrl+Alt+Delete. Make administrator grants full control of this PC after
  confirmation. Sign out and back in for the new rights to take effect.

  If you cannot sign in, use the Windows sign-in recovery options or contact
  the PC administrator. For Windows Recovery Environment, use Shift while
  choosing Restart on the sign-in screen. Have your BitLocker key ready.

Validation
  Built and inspected on Linux. The interface was previewed on Mono using
  sample data. The Windows system actions have not been tested on Windows.

Microsoft references
  https://learn.microsoft.com/windows-server/administration/windows-commands/chkdsk
  https://learn.microsoft.com/windows-server/administration/windows-commands/chkntfs
  https://learn.microsoft.com/windows/win32/api/lmaccess/nf-lmaccess-netusersetinfo
  https://learn.microsoft.com/windows/win32/api/lmaccess/nf-lmaccess-netlocalgroupaddmembers
  https://support.microsoft.com/windows/experience/backup-recovery/recovery-options-in-windows
