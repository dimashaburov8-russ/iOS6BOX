"""Prepare the jailbroken iOS 6 device bundle locally, with no Mac.

FirmwareKit's Swift/Windows path handling dislikes the Cyrillic workspace
path, so the work happens in an ASCII temp directory and the result is copied
back into the project.
"""

from __future__ import annotations

import json
import os
import shutil
import subprocess
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
FWKIT = ROOT / "tools" / "firmwarekit" / "firmwarekit.exe"
# Keep the path short: Windows MAX_PATH breaks FirmwareKit's nested cache dirs.
BUILD = Path("C:/i6prep")
IPSW = ROOT / "firmware" / "iPhone2,1_6.1_10B141_Restore.ipsw"
CATALOG = ROOT / "tools" / "firmware-catalog.json"
OUT = ROOT / "devices" / "n88ap-10B141"
LOG = ROOT / "logs" / "prepare-device.log"


def main() -> int:
    if BUILD.exists():
        shutil.rmtree(BUILD)
    BUILD.mkdir(parents=True)

    ipsw = BUILD / "firmware.ipsw"
    catalog = BUILD / "catalog.json"
    work = BUILD / "device"
    work.mkdir()
    try:
        os.link(IPSW, ipsw)  # hard link: no extra 800 MB copy
    except OSError:
        shutil.copy2(IPSW, ipsw)
    shutil.copy2(CATALOG, catalog)

    plan = OUT / "jailbreak.json"
    backup = BUILD / "jailbreak-plan.json"
    if plan.is_file():
        backup.write_bytes(plan.read_bytes())

    cmd = [str(FWKIT), "create", "--catalog", str(catalog), "--id", "n88ap-10B141",
           "--ipsw", str(ipsw), "--out", str(work), "--jailbreak", "--skip-setup"]
    LOG.parent.mkdir(parents=True, exist_ok=True)
    print(" ".join(cmd), flush=True)
    with LOG.open("w", encoding="utf-8", errors="replace") as f:
        proc = subprocess.run(cmd, cwd=BUILD, stdout=f, stderr=subprocess.STDOUT)

    if proc.returncode == 0:
        if OUT.exists():
            shutil.rmtree(OUT)
        shutil.copytree(work, OUT)
        if backup.is_file():
            (OUT / "jailbreak.json").write_bytes(backup.read_bytes())
        for p in ("kboot.bin", "nor.bin", "nand"):
            q = OUT / p
            print(f"  {p}: {'yes' if q.exists() else 'NO'}", flush=True)
    else:
        if backup.is_file():
            OUT.mkdir(parents=True, exist_ok=True)
            (OUT / "jailbreak.json").write_bytes(backup.read_bytes())
        print(LOG.read_text(encoding="utf-8", errors="replace")[-4000:], flush=True)
    print("exit", proc.returncode, "log:", LOG, flush=True)
    return proc.returncode


if __name__ == "__main__":
    raise SystemExit(main())
