"""Build qemu-ios (with the Apple machine models) in the portable MSYS2.

Run after bootstrap.py:  py -3 tools/build_qemu.py

The build happens under the temp build area (an ASCII path), and the final
qemu-system-arm.exe plus its DLLs are copied into tools/qemu/.
"""

from __future__ import annotations

import os
import shutil
import subprocess
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
BUILD = Path(tempfile.gettempdir()) / "opencode" / "ios6box-build"
MSYS = BUILD / "msys64"
SRC = BUILD / "qemu-ios"
OUT = ROOT / "tools" / "qemu"
LOG = ROOT / "logs" / "build-qemu.log"


def msys_path(p: Path) -> str:
    s = str(p).replace("\\", "/")
    drive, rest = s.split(":", 1)
    return "/" + drive.lower() + rest


def run(script: str, *, check: bool = True) -> int:
    LOG.parent.mkdir(parents=True, exist_ok=True)
    env = os.environ.copy()
    env["MSYSTEM"] = "MINGW64"
    env["PATH"] = str(MSYS / "usr" / "bin") + ";" + str(MSYS / "mingw64" / "bin") + ";" + env.get("PATH", "")
    env["HOME"] = str(BUILD / "home")
    (BUILD / "home").mkdir(exist_ok=True)
    bash = MSYS / "usr" / "bin" / "bash.exe"
    cmd = [str(bash), "-lc", script]
    with LOG.open("a", encoding="utf-8", errors="replace") as f:
        f.write(f"\n>>> {script}\n")
        f.flush()
        proc = subprocess.run(cmd, env=env, stdout=f, stderr=subprocess.STDOUT)
    if check and proc.returncode:
        raise SystemExit(f"failed ({proc.returncode}): {script}\nsee {LOG}")
    return proc.returncode


def main() -> int:
    if not (MSYS / "usr" / "bin" / "bash.exe").is_file():
        raise SystemExit("MSYS2 is missing; run tools/bootstrap.py first")
    if not (SRC / "configure").is_file():
        raise SystemExit("qemu-ios source is missing; run tools/bootstrap.py first")

    LOG.write_text("qemu-ios build log\n", encoding="utf-8")
    print(f"log: {LOG}", flush=True)

    print("[1/4] initialising MSYS2 and installing build tools", flush=True)
    run("pacman-key --init 2>/dev/null || true")
    # The default mirror/keyring settings do not work on every network.
    # Point pacman at the repo host that is reachable here and skip signing.
    run(
        "cat > /etc/pacman.conf <<'EOF'\n"
        "[options]\n"
        "SigLevel = Never\n"
        "Architecture = x86_64\n"
        "[mingw64]\n"
        "Server = https://repo.msys2.org/mingw/x86_64\n"
        "[msys]\n"
        "Server = https://repo.msys2.org/msys/x86_64\n"
        "EOF"
    )
    run("pacman -Syy --noconfirm")
    run(
        "pacman -S --noconfirm --needed "
        "make python git pkgconf diffutils "
        "mingw-w64-x86_64-toolchain mingw-w64-x86_64-glib2 "
        "mingw-w64-x86_64-pixman mingw-w64-x86_64-openssl "
        "mingw-w64-x86_64-sdl2-compat mingw-w64-x86_64-meson "
        "mingw-w64-x86_64-ninja"
    )
    run("python -m pip install --user distlib 2>/dev/null || true", check=False)

    print("[2/4] configuring qemu-ios", flush=True)
    src = msys_path(SRC)
    # A previous configure may have cached the wrong linker flags; start clean.
    run(f"cd {src} && rm -rf build && mkdir -p build && cd build && "
        "../configure --target-list=arm-softmmu --enable-sdl --disable-capstone "
        "--disable-fuse --disable-docs --disable-slirp --disable-werror "
        "--extra-cflags=-I/mingw64/include "
        "--extra-ldflags='-L/mingw64/lib -lcrypto'"
    )

    print("[3/4] compiling", flush=True)
    # Only the emulator binary is needed; QEMU's unit tests use POSIX-only
    # helpers (setenv/timegm) that do not compile under MinGW.
    run(f"cd {src}/build && ninja -j$(nproc 2>/dev/null || echo 2) qemu-system-arm.exe")

    print("[4/4] installing into tools/qemu/", flush=True)
    exe = SRC / "build" / "qemu-system-arm.exe"
    if not exe.is_file():
        raise SystemExit(f"build produced no {exe}; see {LOG}")
    OUT.mkdir(parents=True, exist_ok=True)
    shutil.copy2(exe, OUT / "qemu-system-arm.exe")
    dlls = MSYS / "mingw64" / "bin"
    for dll in dlls.glob("*.dll"):
        if not (OUT / dll.name).exists():
            shutil.copy2(dll, OUT / dll.name)
    print(f"installed: {OUT / 'qemu-system-arm.exe'}", flush=True)
    run(f"{msys_path(OUT / 'qemu-system-arm.exe')} -M help | grep -i -E 'n88|iPhone-4|iPod-Touch-4G' || true", check=False)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
