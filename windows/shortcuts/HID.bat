@echo off
setlocal EnableExtensions EnableDelayedExpansion
rem Run from the recovery prompt. Never use tools from the offline image.
pushd "%SystemRoot%\System32" || exit /b 1
color 0A
set "letters=C D E F G H I J K L M N O P Q R S T U V W X Y Z"

:scan
set "target="
set "found="
set /a count=0 >nul
for %%D in (%letters%) do if /i not "%%D:"=="%SystemDrive%" (
    if exist "%%D:\Windows\System32\Config\SYSTEM" if exist "%%D:\Windows\explorer.exe" (
        set "found=!found! %%D"
        set "target=%%D:"
        set /a count+=1 >nul
    )
)
if !count! equ 1 goto menu
set "target="
if !count! equ 0 goto menu
:pick
call :header
echo    More than one Windows installation found.
echo    Drive letters    !found!
echo.
set "pick="
set /p "pick=   Choose a letter or press Enter to return to the prompt  /  "
if not defined pick goto done
for %%D in (!found!) do if /i "!pick!"=="%%D" set "target=%%D:"
if not defined target goto pick

:menu
call :header
if defined target (
    echo    WINDOWS    !target!\Windows                 DIAGNOSTICS  /  READ ONLY
    echo.
    echo    [1]  Input and display installation history
    echo    [2]  Third-party driver packages
) else (
    echo    NO OFFLINE WINDOWS FOUND
    echo    Check the disk connection. BitLocker may need a recovery key.
    echo    If Windows is running, boot Windows Recovery first.
)
echo.
echo    [3]  Input stops after sign-in  /  Safe Mode steps
echo    [4]  Undo an app or driver      /  System Restore steps
echo.
echo    [R]  Rescan disks                  [Q]  Return to command prompt
echo  -------------------------------------------------------::::::////
echo.
set "key="
set /p "key=   Select  /  "
if not defined key goto done
if /i "!key!"=="Q" goto done
if /i "!key!"=="R" goto scan
if "!key!"=="3" goto safe
if "!key!"=="4" goto restore
if not defined target goto menu
if not exist "!target!\Windows\System32\Config\SYSTEM" goto scan
if "!key!"=="1" goto history
if "!key!"=="2" goto drivers
goto menu

:history
call :header
set "log=!target!\Windows\INF\setupapi.dev.log"
echo    !log!
echo    Last 2,000 lines  /  Matching sections, newest first.
echo.
if not exist "!log!" (
    echo    Device log unavailable. Check driver packages with option 2.
    goto back
)
rem Stock WinRE has Find but often lacks Findstr. Count in native code.
rem Only run batch expansion on the tail, even for large SetupAPI logs.
set "lines=0"
if exist ".\find.exe" for /f %%N in ('.\find.exe /v /c "" ^< "%log%"') do set "lines=%%N"
if !lines! leq 0 (
    echo    Cannot count device log entries. Try driver packages with option 2.
    goto back
)
set /a "skip=lines-2000" >nul
set "tail="
if !skip! gtr 0 set "tail=skip=!skip!"
rem Record the first match per section. Newer SetupAPI logs put the
rem date after "Section start", older logs put it before.
set "stamp="
for /l %%I in (1,1,6) do set "row%%I="
for /f "usebackq %tail% delims=" %%L in ("%log%") do (
    set "line=%%L"
    set "match="
    if "!line:~0,3!"==">>>" (
        set "stamp="
        if /i "!line:~5,13!"=="Section start" (
            set "stamp=!line:~19,19!"
        ) else if /i "!line:~-13!"=="Section start" (
            set "stamp=!line:~5,19!"
        )
    ) else if "!line:~0,3!"=="<<<" (
        set "stamp="
    ) else if defined stamp (
        for %%K in (keyboard mouse hidclass hidusb kbdhid mouhid display monitor) do (
            if not "!line:%%K=!"=="!line!" set "match=Y"
        )
    )
    if defined match (
        set "row6=!row5!"
        set "row5=!row4!"
        set "row4=!row3!"
        set "row3=!row2!"
        set "row2=!row1!"
        set "row1=!stamp!  !line:~0,51!"
        set "stamp="
    )
)
for /l %%I in (1,1,6) do if defined row%%I echo  !row%%I!
if not defined row1 echo    No matching sections read. Try driver packages with option 2.
goto back

:drivers
call :header
echo    !target!\Windows    /    THIRD-PARTY PACKAGES
echo    Check provider and class. Package dates are not install dates.
echo.
if not exist ".\dism.exe" (
    echo    DISM is unavailable in this recovery image.
    goto back
)
if exist ".\more.com" (
    .\dism.exe /English /Image:%target%\ /Get-Drivers /Format:Table | .\more.com
) else (
    .\dism.exe /English /Image:%target%\ /Get-Drivers /Format:Table
)
goto back

:safe
call :header
echo    03    /    INPUT STOPS AFTER SIGN-IN
echo.
echo    At the Windows sign-in screen, hold Shift and select
echo    Power ^> Restart. Have the BitLocker recovery key ready.
echo.
echo    Troubleshoot ^> Advanced options ^> Startup Settings ^> Restart
echo    Choose 4 for Safe Mode. Sign in with your password, not a PIN.
echo.
echo    If input works, open Task Manager ^> Startup apps. Disable the
echo    suspected app, then restart normally and test. If input still
echo    fails, check System Restore with option 4.
goto back

:restore
call :header
echo    04    /    SYSTEM RESTORE
echo.
echo    Return to the command prompt with Q, then type EXIT.
echo    In Windows Setup choose Repair my PC. In Windows Recovery choose
echo    Troubleshoot ^> Advanced options ^> System Restore.
echo.
echo    Select the affected Windows installation. You may need the
echo    BitLocker recovery key. Choose a restore point from before
echo    input failed, then scan for affected programs before confirming.
echo    This can roll back apps, drivers and settings. If there are no
echo    restore points, try Safe Mode with option 3.

:back
echo.
pause
goto menu

:header
cls
echo  ////::::::---------------------------------------------- ARIDLIN
echo    INPUT   /   DISPLAY                               RECOVERY USB
echo  ----------------------------------------------------------------
echo.
exit /b

:done
color
popd
endlocal
exit /b 0
