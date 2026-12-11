"""Build dmg2img and place it where FirmwareKit's Linux backend looks (/usr/bin)."""

from __future__ import annotations

import os
import shutil
import subprocess
import tempfile
import urllib.request
import tarfile
import io
from pathlib import Path

BUILD = Path(tempfile.gettempdir()) / "opencode" / "ios6box-build"
MSYS = BUILD / "msys64"
SRC = BUILD / "dmg2img"
URL = "https://github.com/foxlet/dmg2img/archive/refs/heads/master.tar.gz"


def msys(cmd: str, *, cwd: Path | None = None) -> None:
    env = os.environ.copy()
    env["MSYSTEM"] = "MINGW64"
    env["PATH"] = str(MSYS / "usr" / "bin") + ";" + str(MSYS / "mingw64" / "bin") + ";" + env.get("PATH", "")
    env["HOME"] = str(BUILD / "home")
    wd = str(cwd).replace("\\", "/") if cwd else None
    script = (f"cd {wd} && " if wd else "") + cmd
    subprocess.run([str(MSYS / "usr" / "bin" / "bash.exe"), "-lc", script], env=env, check=True)


def main() -> int:
    msys("pacman -S --noconfirm --needed mingw-w64-x86_64-zlib mingw-w64-x86_64-bzip2 coreutils")
    if not (SRC / "Makefile").is_file():
        data = urllib.request.urlopen(urllib.request.Request(URL, headers={"User-Agent": "Mozilla/5.0"}), timeout=120).read()
        with tarfile.open(fileobj=io.BytesIO(data)) as t:
            members = []
            for m in t.getmembers():
                p = m.name.split("/", 1)
                if len(p) < 2:
                    continue
                m.name = p[1]
                members.append(m)
            t.extractall(SRC, members=members, filter="data")
    msys("make clean || true; make dmg2img", cwd=SRC)
    exe = SRC / "dmg2img.exe"
    if not exe.is_file():
        raise SystemExit("dmg2img.exe was not produced")
    dest = Path("C:/usr/bin")
    dest.mkdir(parents=True, exist_ok=True)
    shutil.copy2(exe, dest / "dmg2img.exe")
    truncate = MSYS / "usr" / "bin" / "truncate.exe"
    if truncate.is_file():
        shutil.copy2(truncate, dest / "truncate.exe")
    print("installed", dest / "dmg2img.exe")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
