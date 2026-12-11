"""Download the Swift Windows toolchain and copy only the runtime DLLs
needed by the CI-built firmwarekit.exe. No system-wide install is performed.
"""

from __future__ import annotations

import os
import shutil
import subprocess
import tempfile
import urllib.request
from pathlib import Path

BUILD = Path(tempfile.gettempdir()) / "opencode" / "ios6box-build"
URL = (
    "https://download.swift.org/swift-6.4.1-release/windows10/"
    "swift-6.4.1-RELEASE/swift-6.4.1-RELEASE-windows10.exe"
)
EXE = BUILD / "swift-toolchain.exe"
OUT = Path(__file__).resolve().parent / "firmwarekit"
MSYS = BUILD / "msys64"


def msys_run(cmd: str) -> None:
    env = os.environ.copy()
    env["MSYSTEM"] = "MINGW64"
    env["PATH"] = str(MSYS / "usr" / "bin") + ";" + str(MSYS / "mingw64" / "bin") + ";" + env.get("PATH", "")
    env["HOME"] = str(BUILD / "home")
    bash = MSYS / "usr" / "bin" / "bash.exe"
    print(">>>", cmd, flush=True)
    subprocess.run([str(bash), "-lc", cmd], env=env, check=True)


def main() -> int:
    BUILD.mkdir(parents=True, exist_ok=True)
    if not EXE.is_file():
        print(f"downloading Swift toolchain ({URL})", flush=True)
        req = urllib.request.Request(URL, headers={"User-Agent": "Mozilla/5.0"})
        with urllib.request.urlopen(req, timeout=180) as r, open(EXE.with_suffix(".part"), "wb") as f:
            total = int(r.headers.get("Content-Length") or 0)
            done = 0
            while chunk := r.read(1 << 20):
                f.write(chunk)
                done += len(chunk)
                if total and done % (128 << 20) < (1 << 20):
                    print(f"  {done/1e9:.2f}/{total/1e9:.2f} GB", flush=True)
        EXE.with_suffix(".part").replace(EXE)
    else:
        print("cached:", EXE, flush=True)

    msys_run("pacman -S --noconfirm --needed p7zip")
    work = BUILD / "swift-extract"
    if not (work / "SwiftCore.dll").is_file():
        work.mkdir(exist_ok=True)
        msys_run(f"cd {str(BUILD).replace(chr(92), '/')} && 7z x -y swift-toolchain.exe -oswift-extract > /dev/null")
    dlls = list(work.rglob("*.dll"))
    print("DLLs found:", len(dlls), flush=True)
    needed = ["swiftCore.dll", "swift_Concurrency.dll", "swift_StringProcessing.dll",
              "swiftWinSDK.dll", "swiftCRT.dll", "FoundationEssentials.dll", "Foundation.dll",
              "FoundationInternationalization.dll", "swiftDispatch.dll", "BlocksRuntime.dll",
              "FoundationNetworking.dll"]
    OUT.mkdir(parents=True, exist_ok=True)
    for name in needed:
        matches = [p for p in dlls if p.name.lower() == name.lower()]
        if not matches:
            print("MISSING", name, flush=True)
            continue
        shutil.copy2(matches[0], OUT / name)
        print("copied", name, flush=True)
    print("runtime dir:", OUT, flush=True)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
