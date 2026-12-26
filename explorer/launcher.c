#include <windows.h>
#include <wchar.h>

int WINAPI wWinMain(HINSTANCE instance, HINSTANCE previous, LPWSTR args, int show) {
    wchar_t root[32768], exe[32768], cmd[32768];
    DWORD size = GetModuleFileNameW(NULL, root, 32768);
    if (!size || size >= 32730) return 1;
    *wcsrchr(root,L'\\') = 0;
    swprintf(exe,32768,L"%ls\\runtime\\pythonw.exe",root);
    if (swprintf(cmd,32768,L"pythonw.exe -I -B \"%ls\\explorer\\app.py\" %ls",root,args)<0) return 1;
    STARTUPINFOW startup = { sizeof(startup) };
    PROCESS_INFORMATION process = {0};
    SetEnvironmentVariableW(L"QT_PLUGIN_PATH",NULL);
    SetEnvironmentVariableW(L"QT_QPA_PLATFORM_PLUGIN_PATH",NULL);
    if (!CreateProcessW(exe,cmd,NULL,NULL,FALSE,0,NULL,NULL,&startup,&process)) {
        MessageBoxW(NULL,L"Extract the complete folder first.",L"Aridlin Files",MB_ICONERROR);
        return 1;
    }
    CloseHandle(process.hThread);
    WaitForSingleObject(process.hProcess,INFINITE);
    DWORD code=1;
    GetExitCodeProcess(process.hProcess,&code);
    CloseHandle(process.hProcess);
    if (code) MessageBoxW(NULL,L"Check the extracted Python and Qt runtime.",L"Aridlin Files",MB_ICONERROR);
    return code;
}
