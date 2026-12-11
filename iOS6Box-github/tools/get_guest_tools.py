"""Fetch the prebuilt guest tools from the official Light Touch macOS release."""

from __future__ import annotations

import json
import urllib.request
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / "tools" / "firmwarekit" / "resources" / "guest-tools"
API = "https://api.github.com/repos/samhenrigold/LightTouchMac/releases/latest"


def main() -> int:
    rel = json.loads(urllib.request.urlopen(
        urllib.request.Request(API, headers={"User-Agent": "Mozilla/5.0"}), timeout=60).read())
    asset = next(a for a in rel["assets"] if "universal.zip" in a["name"])
    url = asset["browser_download_url"]
    print("downloading", url, asset["size"] / 1e6, "MB", flush=True)
    req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"})
    with urllib.request.urlopen(req, timeout=300) as r:
        data = r.read()
    print("got", len(data), flush=True)
    z = zipfile.ZipFile(__import__("io").BytesIO(data))
    names = [n for n in z.namelist() if "guest-tools" in n.lower()]
    print("guest-tools entries:", len(names), flush=True)
    print("\n".join(names[:60]), flush=True)
    OUT.mkdir(parents=True, exist_ok=True)
    prefix = None
    for n in names:
        parts = n.split("/")
        i = next((i for i, p in enumerate(parts) if p.lower() == "guest-tools"), None)
        if i is None or n.endswith("/"):
            continue
        relname = "/".join(parts[i + 1:])
        if not relname:
            continue
        target = OUT / relname
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_bytes(z.read(n))
    print("wrote", OUT, flush=True)
    print("it_pbd:", (OUT / "it_pbd").is_file(), flush=True)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
