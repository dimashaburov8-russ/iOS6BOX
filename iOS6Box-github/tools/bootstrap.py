"""One-shot bootstrap: download everything a user needs and lay it out.

Run: py -3 tools/bootstrap.py

Downloads (nothing is distributed with the project itself):
  * the full upstream firmware catalogue -> tools/firmware-catalog.json
  * iPhone2,1 iOS 6.1 (10B141) IPSW      -> firmware/
  * a portable MSYS2 base                -> temp build area (ASCII path)
  * qemu-ios source                      -> temp build area

Apple's IPSW is fetched from a public archive mirror for the user's personal
copy. It is never bundled in a release of this project.
"""

from __future__ import annotations

import hashlib
import json
import os
import shutil
import tarfile
import tempfile
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
BUILD = Path(tempfile.gettempdir()) / "opencode" / "ios6box-build"
MSYS = BUILD / "msys64"
SRC = BUILD / "qemu-ios"
CATALOG_URL = (
    "https://raw.githubusercontent.com/samhenrigold/LightTouchMac/main/"
    "LightTouchMac/Resources/firmware-catalog.json"
)
IPSW_URL = (
    "https://archive.org/download/iOS_Firmware_Exhibit_Collection/"
    "iPhone2%2C1_6.1_10B141_Restore.ipsw"
)
IPSW_SHA1 = "db88aa859cb15af1c70e5e4b30e4056367bd998d"
MSYS_URL = (
    "https://github.com/msys2/msys2-installer/releases/download/"
    "nightly-x86_64/msys2-base-x86_64-latest.tar.xz"
)
QEMU_URL = "https://github.com/samhenrigold/qemu-ios/archive/refs/heads/main.tar.gz"


def download(url: str, dest: Path) -> Path:
    dest.parent.mkdir(parents=True, exist_ok=True)
    if dest.is_file() and dest.stat().st_size > 0:
        print(f"cached: {dest}", flush=True)
        return dest
    print(f"downloading {url} -> {dest}", flush=True)
    tmp = dest.with_suffix(dest.suffix + ".part")
    req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0 (iOS6Box bootstrap)"})
    with urllib.request.urlopen(req, timeout=120) as r, open(tmp, "wb") as f:
        total = int(r.headers.get("Content-Length") or 0)
        done = 0
        while chunk := r.read(1 << 20):
            f.write(chunk)
            done += len(chunk)
            if total and done % (32 << 20) < (1 << 20):
                print(f"  {done/1e6:.0f}/{total/1e6:.0f} MB", flush=True)
    tmp.replace(dest)
    return dest


def sha1(path: Path) -> str:
    h = hashlib.sha1()
    with open(path, "rb") as f:
        while b := f.read(1 << 20):
            h.update(b)
    return h.hexdigest()


def extract_tar(archive: Path, dest: Path, *, strip: int = 0) -> None:
    dest.mkdir(parents=True, exist_ok=True)
    marker = dest / ".extracted"
    if marker.is_file():
        return
    print(f"extracting {archive.name} -> {dest}", flush=True)
    with tarfile.open(archive) as t:
        members = t.getmembers()
        if strip:
            for m in members:
                parts = m.name.split("/", strip)
                m.name = "/".join(parts[strip:])
                if not m.name:
                    continue
                target = dest / m.name
                if strip and not str(target.resolve()).startswith(str(dest.resolve())):
                    continue
            members = [m for m in members if m.name]
        t.extractall(dest, members=members, filter="data")
    marker.write_text(archive.name, encoding="utf-8")


def main() -> int:
    BUILD.mkdir(parents=True, exist_ok=True)
    (ROOT / "firmware").mkdir(exist_ok=True)
    (ROOT / "devices").mkdir(exist_ok=True)
    (ROOT / "logs").mkdir(exist_ok=True)
    (ROOT / "tools" / "qemu").mkdir(parents=True, exist_ok=True)

    download(CATALOG_URL, ROOT / "tools" / "firmware-catalog.json")

    ipsw = download(IPSW_URL, ROOT / "firmware" / "iPhone2,1_6.1_10B141_Restore.ipsw")
    digest = sha1(ipsw)
    if digest != IPSW_SHA1:
        raise SystemExit(f"IPSW SHA-1 mismatch: {digest} (expected {IPSW_SHA1})")
    print("IPSW SHA-1 OK", flush=True)
    (ROOT / "firmware" / "active.json").write_text(
        json.dumps({"ipsw": str(ipsw), "entry": "n88ap-10B141"}, indent=2), encoding="utf-8"
    )

    msys = download(MSYS_URL, BUILD / "msys2-base.tar.xz")
    if not (MSYS / "usr" / "bin" / "bash.exe").is_file():
        extract_tar(msys, MSYS, strip=1)

    src = download(QEMU_URL, BUILD / "qemu-ios.tar.gz")
    if not (SRC / "configure").is_file():
        extract_tar(src, SRC, strip=1)

    print(json.dumps({
        "catalog": str(ROOT / "tools" / "firmware-catalog.json"),
        "ipsw": str(ipsw),
        "msys2": str(MSYS),
        "qemu_ios_source": str(SRC),
        "next": "py -3 tools/build_qemu.py",
    }, indent=2), flush=True)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
