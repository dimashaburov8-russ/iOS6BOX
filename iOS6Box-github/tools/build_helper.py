"""Build a tiny LightTouchDevice-compatible launcher around tools/helper.py."""

from __future__ import annotations

import os
import shutil
import subprocess
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
FWKIT = ROOT / "tools" / "firmwarekit"
BUILD = Path(tempfile.gettempdir()) / "opencode" / "ios6box-build"
MSYS = BUILD / "msys64"

C = r'''
#include <windows.h>
#include <wchar.h>
#include <stdio.h>

static void esc_arg(const wchar_t *in, wchar_t *out, size_t n) {
    size_t j = 0;
    out[j++] = L'"';
    for (size_t i = 0; in[i] && j + 4 < n; i++) {
        if (in[i] == L'\\') { out[j++] = L'\\'; out[j++] = L'\\'; }
        else if (in[i] == L'"') { out[j++] = L'\\'; out[j++] = L'"'; }
        else out[j++] = in[i];
    }
    out[j++] = L'"';
    out[j] = 0;
}

int wmain(int argc, wchar_t **argv) {
    wchar_t exe[MAX_PATH];
    GetModuleFileNameW(NULL, exe, MAX_PATH);
    wchar_t *p = wcsrchr(exe, L'\\');
    if (p) wcscpy(p + 1, L"helper.py"); else wcscpy(exe, L"helper.py");
    wchar_t arg[32768];
    if (argc > 1) esc_arg(argv[1], arg, 32768); else wcscpy(arg, L"\"{}\"");
    wchar_t cmd[40000];
    swprintf(cmd, 40000, L"\"C:\\Windows\\py.exe\" -3 \"%ls\" %ls", exe, arg);
    STARTUPINFOW si; PROCESS_INFORMATION pi;
    ZeroMemory(&si, sizeof(si)); ZeroMemory(&pi, sizeof(pi));
    si.cb = sizeof(si);
    if (!CreateProcessW(NULL, cmd, NULL, NULL, TRUE, 0, NULL, NULL, &si, &pi)) return 1;
    WaitForSingleObject(pi.hProcess, INFINITE);
    DWORD code = 0;
    GetExitCodeProcess(pi.hProcess, &code);
    CloseHandle(pi.hThread); CloseHandle(pi.hProcess);
    return (int)code;
}
'''


def main() -> int:
    helper_py = (ROOT / "tools" / "helper.py").resolve()
    raw = str(helper_py).encode("utf-8")
    escaped = "".join(f"\\x{b:02x}" for b in raw)
    c_source = C.replace(
        '    wchar_t exe[MAX_PATH];\n'
        '    GetModuleFileNameW(NULL, exe, MAX_PATH);\n'
        '    wchar_t *p = wcsrchr(exe, L\'\\\\\');\n'
        '    if (p) wcscpy(p + 1, L"helper.py"); else wcscpy(exe, L"helper.py");',
        '    const char utf8path[] = "' + escaped + '";\n'
        '    wchar_t exe[MAX_PATH];\n'
        '    MultiByteToWideChar(CP_UTF8, 0, utf8path, -1, exe, MAX_PATH);',
    )
    src = BUILD / "helper_launcher.c"
    src.write_text(c_source, encoding="ascii")
    env = os.environ.copy()
    env["MSYSTEM"] = "MINGW64"
    env["PATH"] = str(MSYS / "usr" / "bin") + ";" + str(MSYS / "mingw64" / "bin") + ";" + env.get("PATH", "")
    env["HOME"] = str(BUILD / "home")
    out = BUILD / "helper.exe"
    subprocess.run([str(MSYS / "usr" / "bin" / "bash.exe"), "-lc",
                    f"cd /c/Users/Admin/AppData/Local/Temp/opencode/ios6box-build && "
                    f"gcc -municode -O2 -o helper.exe helper_launcher.c"], env=env, check=True)
    target = FWKIT / "LightTouchDevice.exe"
    if target.is_file() and not (FWKIT / "LightTouchDevice-ci.exe").is_file():
        shutil.copy2(target, FWKIT / "LightTouchDevice-ci.exe")
    shutil.copy2(out, target)
    print("installed", target)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
