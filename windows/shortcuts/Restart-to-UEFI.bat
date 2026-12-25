@echo off
echo Save all work. This restarts the PC into UEFI firmware settings.
"%SystemRoot%\System32\choice.exe" /M "Restart now"
if errorlevel 2 exit /b
"%SystemRoot%\System32\shutdown.exe" /r /fw /t 0
if errorlevel 1 (
  echo Use Run as administrator. The PC must support UEFI firmware restart.
  pause
)
