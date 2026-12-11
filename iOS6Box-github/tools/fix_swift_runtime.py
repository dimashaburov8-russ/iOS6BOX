"""Use Swift 6.2.4 runtime DLLs, matching the Windows CI build of firmwarekit."""

from __future__ import annotations

import shutil
import subprocess
import tempfile
import urllib.request
from pathlib import Path

BUILD = Path(tempfile.gettempdir()) / "opencode" / "ios6box-build"
URL = (
    "https://download.swift.org/swift-6.2.4-release/windows10/"
    "swift-6.2.4-RELEASE/swift-6.2.4-RELEASE-windows10.exe"
)
EXE = BUILD / "swift-6.2.4.exe"
TOOLCHAIN = Path("C:/Users/Admin/AppData/Local/Programs/Swift/Toolchains")
OUT = Path(__file__).resolve().parent / "firmwarekit"


def main() -> int:
    if not EXE.is_file():
        print("downloading Swift 6.2.4", flush=True)
        req = urllib.request.Request(URL, headers={"User-Agent": "Mozilla/5.0"})
        with urllib.request.urlopen(req, timeout=180) as r, open(EXE.with_suffix(".part"), "wb") as f:
            total = int(r.headers.get("Content-Length") or 0)
            done = 0
            while chunk := r.read(1 << 20):
                f.write(chunk)
                done += len(chunk)
                if total and done % (256 << 20) < (1 << 20):
                    print(f"  {done/1e9:.2f}/{total/1e9:.2f} GB", flush=True)
        EXE.with_suffix(".part").replace(EXE)
    print("installing quietly", flush=True)
    subprocess.run([str(EXE), "/install", "/passive", "/norestart", "/log", str(BUILD / "swift624-install.log")],
                   check=True, timeout=1800)

    candidates = sorted(TOOLCHAIN.glob("6.2.4*"))
    if not candidates:
        raise SystemExit("Swift 6.2.4 toolchain directory not found")
    bin_dir = candidates[0] / "usr" / "bin"
    OUT.mkdir(parents=True, exist_ok=True)
    for dll in OUT.glob("*.dll"):
        dll.unlink()
    n = 0
    for dll in bin_dir.rglob("*.dll"):
        shutil.copy2(dll, OUT / dll.name)
        n += 1
    print(f"copied {n} Swift 6.2.4 DLLs into {OUT}", flush=True)

    # Free space: the toolchain itself is no longer needed to run firmwarekit.
    print("cleaning up downloaded/installed toolchains", flush=True)
    for p in candidates + sorted(TOOLCHAIN.glob("6.4.1*")):
        shutil.rmtree(p, ignore_errors=True)
    for p in (EXE, BUILD / "swift-toolchain.exe", BUILD / "swift-layout", BUILD / "swift-extract"):
        if p.is_dir():
            shutil.rmtree(p, ignore_errors=True)
        elif p.is_file():
            p.unlink(missing_ok=True)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
