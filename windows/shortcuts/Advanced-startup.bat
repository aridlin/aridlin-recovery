@echo off
echo Save all work. This restarts the PC into Windows advanced startup.
"%SystemRoot%\System32\choice.exe" /M "Restart now"
if errorlevel 2 exit /b
"%SystemRoot%\System32\shutdown.exe" /r /o /t 0
if errorlevel 1 (
  echo Use Run as administrator.
  pause
)
