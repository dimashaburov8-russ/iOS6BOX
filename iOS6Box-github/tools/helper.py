"""Minimal LightTouchDevice-compatible helper for firmwarekit on Windows.

It answers the `machines` query with the QEMU-iOS machines and runs `oneshot`
boots through the locally built qemu-system-arm.exe. It is not a general
Light Touch runtime: it exists only so FirmwareKit can prepare a device.
"""

from __future__ import annotations

import json
import re
import subprocess
import sys
import time
from pathlib import Path

TOOLS = Path(__file__).resolve().parent
QEMU = TOOLS / "qemu" / "qemu-system-arm.exe"

CLCD = dict(panelMin=64, panelMaxWidth=1024, panelMaxHeight=511, panelWidthStep=2, panelMaxPixels=0)
A4 = dict(panelMin=64, panelMaxWidth=2047, panelMaxHeight=2047, panelWidthStep=16, panelMaxPixels=0x900000 // 4)


def device(machine, board, w, h, scale, orient, cell, usb, compass, panel):
    return {
        "machine": machine, "board": board,
        "screenWidth": w, "screenHeight": h, "screenScale": scale,
        "defaultOrientation": orient, "hasCellular": cell, "hasUSBHost": usb,
        "hasCompass": compass, **panel,
    }


DEVICES = [
    device("iPod-Touch", "n72ap", 320, 480, 1, 0, False, False, False, CLCD),
    device("iPod-Touch-1G", "n45ap", 320, 480, 1, 0, False, False, False, CLCD),
    device("iPhone-2G", "m68ap", 320, 480, 1, 0, True, False, False, CLCD),
    device("n18", "n18ap", 320, 480, 1, 0, False, False, False, CLCD),
    device("n88", "n88ap", 320, 480, 1, 0, True, False, True, CLCD),
    device("ipad1", "k48ap", 1024, 768, 1, 1, False, True, True, A4),
    device("iPod-Touch-4G", "n81ap", 640, 960, 2, 0, False, True, False, A4),
    device("iPhone-4", "n90ap", 640, 960, 2, 0, True, True, True, A4),
]


def oneshot(config_path: str) -> None:
    cfg = json.loads(Path(config_path).read_text(encoding="utf-8"))
    boot = cfg.get("boot", {})
    argv = [str(a) for a in boot.get("argv", [])]
    serial = cfg.get("serialLog")
    stop = cfg.get("stopMarker")
    stop_pattern = cfg.get("stopPattern")
    timeout = float(cfg.get("timeout", 120))
    started = time.monotonic()
    proc = subprocess.Popen([str(QEMU)] + argv, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    marker = False
    while proc.poll() is None and time.monotonic() - started < timeout:
        if (stop or stop_pattern) and serial and Path(serial).is_file():
            try:
                text = Path(serial).read_text(encoding="latin-1", errors="replace")
            except OSError:
                text = ""
            if stop and stop in text:
                marker = True
                break
            if stop_pattern and re.search(stop_pattern, text):
                marker = True
                break
        time.sleep(0.2)
    if marker and proc.poll() is None:
        proc.terminate()
        try:
            proc.wait(timeout=10)
        except subprocess.TimeoutExpired:
            proc.kill()
    code = proc.wait()
    result = {"oneshot": {"exited": True, "exitCode": int(code), "marker": marker,
                          "seconds": time.monotonic() - started}}
    print(json.dumps(result), flush=True)


def main() -> int:
    launch = json.loads(sys.argv[1])
    mode = launch.get("mode", {})
    if "machines" in mode:
        print(json.dumps({"machines": DEVICES}), flush=True)
        return 0
    if "oneshot" in mode:
        oneshot(mode["oneshot"]["config"])
        return 0
    if "parkprobe" in mode:
        return 0
    print("unsupported helper mode", file=sys.stderr)
    return 2


if __name__ == "__main__":
    raise SystemExit(main())
