"""Report what is installed and what is still missing."""

from __future__ import annotations

import hashlib
import json
import subprocess
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
ENTRY = "n88ap-10B141"
IPSW = ROOT / "firmware" / "iPhone2,1_6.1_10B141_Restore.ipsw"
QEMU = ROOT / "tools" / "qemu" / "qemu-system-arm.exe"
BUNDLE = ROOT / "devices" / ENTRY
EXPECTED_SHA1 = "db88aa859cb15af1c70e5e4b30e4056367bd998d"


def sha1(path: Path) -> str:
    h = hashlib.sha1()
    with open(path, "rb") as f:
        while b := f.read(1 << 20):
            h.update(b)
    return h.hexdigest()


def main() -> int:
    checks = {}
    checks["python"] = True
    checks["catalog"] = (ROOT / "tools" / "firmware-catalog.json").is_file()
    checks["ipsw"] = IPSW.is_file() and sha1(IPSW) == EXPECTED_SHA1
    checks["qemu"] = QEMU.is_file()
    if checks["qemu"]:
        out = subprocess.run([str(QEMU), "-M", "help"], capture_output=True, text=True).stdout
        checks["qemu_machines"] = all(m in out for m in ("n88", "iPhone-4", "iPod-Touch-4G"))
    else:
        checks["qemu_machines"] = False
    checks["device_bundle"] = all((BUNDLE / p).exists() for p in ("kboot.bin", "nand", "nor.bin"))
    checks["jailbreak_plan"] = (BUNDLE / "jailbreak.json").is_file()

    print(json.dumps({"checks": checks, "ready_to_boot": all(checks.values())}, indent=2))
    if not checks["device_bundle"]:
        print("\nMissing: prepared device bundle. Create it on macOS with FirmwareKitCLI")
        print("(see docs/PREPARE-BUNDLE.md), then import devices/<id>/ in the GUI.")
    return 0 if all(checks.values()) else 1


if __name__ == "__main__":
    raise SystemExit(main())
