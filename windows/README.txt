ARIDLIN RECOVERY  /  WINDOWS

Sign in to the Windows installation you administer. Open Recovery.exe on
the recovery media or mount the ISO in Explorer. Windows asks for normal
administrator approval. This unsigned WinForms application targets x64
Windows 10 and 11 with .NET Framework 4.7.2 or newer. It needs no installer.

Restart to Recovery
  Save your work and have the BitLocker recovery key ready. The button
  restarts the running PC into Windows Advanced startup after confirmation.
  If input fails after login, hold Shift and select Restart at sign-in.
  Alternatively, use the Windows Recovery entry on a WinRE edition USB.

  In Recovery, open Troubleshoot and choose Command Prompt under Advanced
  options. To find ARIDTOOLS, type diskpart, list volume, then exit.
  For example, if ARIDTOOLS is G, enter G:\HID.bat to review input and
  display driver history, see third-party drivers or get Safe Mode and
  System Restore instructions. The menu makes no changes to Windows.

Windows OpenSSH Server
  While this window is open, the panel shows the local sshd service and
  its startup mode. Disable SSH permanently affects every user of this
  service on this PC. After confirmation the tool disables startup and
  stops the service, then verifies both settings. An administrator or a
  policy can change the setting later. Existing sessions may remain open.
  Keys, firewall rules and other SSH servers are left alone.

  If the status is unknown, refresh or check Windows Services. The tool
  never installs a server or changes Windows sign-in. The recovery USB's
  live Linux SSH key expires independently when that session ends.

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
  sample data. A disposable Windows VM passed the missing-service check
  and simulated shutdown tests. Stopping an installed Windows OpenSSH
  service and other Windows system changes still need native testing.

Microsoft references
  https://learn.microsoft.com/windows-server/administration/windows-commands/chkdsk
  https://learn.microsoft.com/windows-server/administration/windows-commands/chkntfs
  https://learn.microsoft.com/windows/win32/api/lmaccess/nf-lmaccess-netusersetinfo
  https://learn.microsoft.com/windows/win32/api/lmaccess/nf-lmaccess-netlocalgroupaddmembers
  https://support.microsoft.com/windows/experience/backup-recovery/recovery-options-in-windows
