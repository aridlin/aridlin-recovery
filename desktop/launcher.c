#include <windows.h>
#include <wchar.h>

int WINAPI wWinMain(HINSTANCE instance, HINSTANCE previous, LPWSTR args, int show) {
    wchar_t root[32768], exe[32768];
    DWORD length=GetModuleFileNameW(NULL,root,32768);
    if (!length || length>=32730) return 1;
    *wcsrchr(root,L'\\')=0;
    swprintf(exe,32768,L"%ls\\runtime\\pythonw.exe",root);
    wchar_t cmd[]=L"pythonw.exe -I -B desktop\\app.py";
    STARTUPINFOW start={sizeof(start)};
    PROCESS_INFORMATION process={0};
    SetEnvironmentVariableW(L"QT_PLUGIN_PATH",NULL);
    SetEnvironmentVariableW(L"QT_QPA_PLATFORM_PLUGIN_PATH",NULL);
    if (!CreateProcessW(exe,cmd,NULL,NULL,FALSE,0,NULL,root,&start,&process)) {
        MessageBoxW(NULL,L"Extract the complete folder before launching Aridlin.",L"Aridlin Recovery",MB_ICONERROR);
        return 1;
    }
    CloseHandle(process.hThread);
    WaitForSingleObject(process.hProcess,INFINITE);
    DWORD code=1;
    GetExitCodeProcess(process.hProcess,&code);
    CloseHandle(process.hProcess);
    if (code) MessageBoxW(NULL,L"Aridlin stopped unexpectedly. Check the extracted runtime.",L"Aridlin Recovery",MB_ICONERROR);
    return code;
}
