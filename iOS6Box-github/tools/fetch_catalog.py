"""Download the full upstream firmware catalogue for `firmwarekit create`.

The embedded catalogue in ios6box/catalog_data.py covers the iOS 6 entries we
need for identification and decryption. FirmwareKit expects its own complete
catalogue, which is fetched by this helper when preparing a device on macOS.
"""

import sys
import urllib.request
from pathlib import Path

URL = (
    "https://raw.githubusercontent.com/samhenrigold/LightTouchMac/main/"
    "LightTouchMac/Resources/firmware-catalog.json"
)


def main() -> int:
    out = Path(__file__).resolve().parent / "firmware-catalog.json"
    with urllib.request.urlopen(URL, timeout=60) as r:
        data = r.read()
    out.write_bytes(data)
    print(f"wrote {out} ({len(data)} bytes)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
