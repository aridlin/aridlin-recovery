@echo off
setlocal EnableExtensions DisableDelayedExpansion
set "ERRORLEVEL="
set "SYS=%SystemRoot%\System32"
pushd "%SYS%" || exit /b 1
set "PATH=%SYS%;%SystemRoot%;%SYS%\Wbem"
set "PSModulePath=%SYS%\WindowsPowerShell\v1.0\Modules"

echo ARIDLIN  /  WINDOWS NTFS CHECK
echo Run as administrator on the selected Windows installation.
echo Save your work and back up important files first.
echo.
call :status
if "%ERRORLEVEL%"=="11" goto dirty
if not "%ERRORLEVEL%"=="10" goto unknown

rem @scan
"%SYS%\choice.exe" /C YN /M "Run an online CHKDSK scan on %SystemDrive%?"
if not "%ERRORLEVEL%"=="1" goto cancel
"%SYS%\chkdsk.exe" %SystemDrive% /scan
if not "%ERRORLEVEL%"=="0" goto inconclusive
call :status
if "%ERRORLEVEL%"=="11" goto dirty
if not "%ERRORLEVEL%"=="10" goto unknown
echo CHKDSK reported no errors.
rem @end
echo The Windows NTFS dirty flag is clear.
rem @shutdown
echo Save all work. This requests immediate full shutdown.
"%SYS%\choice.exe" /C YN /M "Shut down now?"
if not "%ERRORLEVEL%"=="1" goto cancel
call :status
if not "%ERRORLEVEL%"=="10" goto unknown
"%SYS%\shutdown.exe" /s /t 0
if not "%ERRORLEVEL%"=="0" goto unknown
rem @end
rem @stay
pause
rem @end
popd
exit /b 0

rem @scan
:inconclusive
echo The scan did not return a clean result. Review the output above.
call :status
if "%ERRORLEVEL%"=="11" goto dirty
echo Run this file again to verify after resolving any errors.
goto stop

rem @end
:dirty
echo Windows reports %SystemDrive% as dirty.
rem @repair
echo CHKDSK /f can modify files. Image a failing disk before attempting repairs.
echo If Windows asks, schedule the check for the next restart.
"%SYS%\choice.exe" /C YN /M "Request CHKDSK repair on %SystemDrive%?"
if not "%ERRORLEVEL%"=="1" goto cancel
call :status
if not "%ERRORLEVEL%"=="11" goto unknown
"%SYS%\chkdsk.exe" %SystemDrive% /f
echo Review the result above. If scheduled, restart into Windows normally
echo and let the disk check finish before running this file again.
rem @end
goto stop

:unknown
echo Could not verify the selected Windows volume or its expected state.
echo Check the errors above and the Windows disk-check logs before retrying.
goto stop

:cancel
echo Stopped at the confirmation prompt.
:stop
pause
popd
exit /b 1

:status
rem Only explicit 10 and 11 results are meaningful. All other codes stop.
"%SYS%\WindowsPowerShell\v1.0\powershell.exe" -NoLogo -NoProfile -NonInteractive -Command ^
  "$ErrorActionPreference='Stop';" ^
  "if (Test-Path 'HKLM:\SYSTEM\CurrentControlSet\Control\MiniNT') { throw 'Boot the installed Windows desktop first.' };" ^
  "$user=[Security.Principal.WindowsPrincipal]::new([Security.Principal.WindowsIdentity]::GetCurrent());" ^
  "if (!$user.IsInRole([Security.Principal.WindowsBuiltInRole]::Administrator)) { throw 'Run as administrator.' };" ^
  "$drive=(Get-CimInstance Win32_OperatingSystem).SystemDrive;" ^
  "if ($drive -notmatch '^[A-Z]:$' -or $drive -ne $env:SystemDrive) { throw 'Unknown Windows drive.' };" ^
  "$vol=@(Get-CimInstance Win32_Volume | Where-Object { $_.DriveLetter -eq $drive });" ^
  "if ($vol.Count -ne 1 -or $vol[0].DriveType -ne 3 -or $vol[0].FileSystem -ne 'NTFS' -or $vol[0].DirtyBitSet -isnot [bool]) { throw 'Cannot verify fixed NTFS volume.' };" ^
  "$info=@(& ($env:SYS+'\fsutil.exe') fsinfo ntfsinfo $drive);" ^
  "if ($LASTEXITCODE -ne 0 -or !$info.Count -or $info[0] -notmatch '0x@SERIAL@\s*$') { throw 'Wrong or unverifiable Windows volume serial.' };" ^
  "if ($vol[0].DirtyBitSet) { exit 11 }; exit 10"
exit /b %ERRORLEVEL%
