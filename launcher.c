#define UNICODE
#include <windows.h>
#include <shlwapi.h>

int WINAPI wWinMain(HINSTANCE instance, HINSTANCE previous, PWSTR args, int show) {
    WCHAR base[MAX_PATH], exe[MAX_PATH];
    WCHAR command[] = L"pythonw.exe -I -B main.py";
    STARTUPINFOW startup = {sizeof(startup)};
    PROCESS_INFORMATION process = {0};
    DWORD status = 1;

    DWORD size = GetModuleFileNameW(NULL, base, MAX_PATH);
    if (size && size < MAX_PATH && PathRemoveFileSpecW(base) &&
        PathAppendW(base, L"runtime") && PathCombineW(exe, base, L"pythonw.exe") &&
        CreateProcessW(exe, command, NULL, NULL, FALSE, 0, NULL, base, &startup, &process)) {
        CloseHandle(process.hThread);
        WaitForSingleObject(process.hProcess, INFINITE);
        GetExitCodeProcess(process.hProcess, &status);
        CloseHandle(process.hProcess);
    }
    if (status) {
        MessageBoxW(NULL, L"启动失败，请完整解压到较短的本地路径，并保留 runtime 文件夹。\n"
                          L"如仍无法启动，请查看 README_DEPLOYMENT.md 中的自检步骤。",
                    L"InvoiceVision", MB_ICONERROR);
    }
    return (int)status;
}
