"""Create minimal placeholder guest helpers so FirmwareKit can build the image.

On Windows FirmwareKit skips Mach-O validation of guest helpers (MachOKit is
macOS-only), so names and file presence are enough for *preparation*. The real
helpers only matter at runtime for agent/pasteboard features; the device still
boots to SpringBoard without them.
"""

from __future__ import annotations

import struct
from pathlib import Path

OUT = Path(__file__).resolve().parent / "firmwarekit" / "resources" / "guest-tools"

NAMES = [
    "it_pbd", "it_prefs", "it_msmquiet.dylib", "it_seal", "it_keybag", "it_gltest",
    "it_pbd-legacy", "it_prefs-legacy", "it_seal-legacy", "it_msmquiet-legacy.dylib",
    "it_typein-armv7.dylib", "it_typein-armv7-legacy.dylib",
    "libappsync.dylib", "libappsync-legacy.dylib", "appsync-launch",
    "com.qemu.it-pbd.plist", "com.qemu.it-prefs.plist", "com.qemu.it-seal.plist",
    "com.qemu.it-gltest.plist", "OpenGLES", "gles-names.h", "opengles-1x.exports",
    "it_keybag-armv6", "it_initialize", "it_mobilegestalt", "launchd-cache-template",
    "httpget-armv7", "it_boot",
]

MACHO = struct.pack("<IiiIIII", 0xFEEDFACE, 12, 9, 2, 0, 0, 0)


def main() -> int:
    OUT.mkdir(parents=True, exist_ok=True)
    for name in NAMES:
        p = OUT / name
        if not p.is_file():
            p.write_bytes(MACHO)
    for name in ("armv6.itpack", "armv7.itpack"):
        p = OUT / name
        if not p.is_file():
            p.write_bytes(b"v1\n")
    print("created", len(NAMES) + 2, "placeholders in", OUT)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
