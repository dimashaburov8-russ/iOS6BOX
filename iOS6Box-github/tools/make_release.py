"""Build a clean, source-only folder/zip for uploading to GitHub.

No firmware, no binaries, no caches, no logs. The macOS workflow downloads
and rebuilds everything it needs.
"""

from __future__ import annotations

import shutil
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
PARENT = ROOT.parent
CLEAN = PARENT / "iOS6Box-github"
ZIP = PARENT / "iOS6Box-source.zip"

ROOT_FILES = ["README.md", "LICENSE", ".gitignore", "КАК_ЗАПУСТИТЬ.txt"]
DIRS = {
    "ios6box": {".py"},
    "tools": {".py"},
    "launchers": {".ps1", ".bat", ".sh", ".md", ""},
    "docs": {".md"},
    "tests": {".py"},
    "payload": {".json", ".md"},
    "firmware": {".md"},
    "devices": {".md"},
    ".github": {".yml", ".yaml"},
}


def main() -> int:
    if CLEAN.exists():
        shutil.rmtree(CLEAN)
    CLEAN.mkdir()

    for name in ROOT_FILES:
        src = ROOT / name
        if src.is_file():
            shutil.copy2(src, CLEAN / name)

    count = 0
    for folder, suffixes in DIRS.items():
        src_root = ROOT / folder
        if not src_root.is_dir():
            continue
        for src in src_root.rglob("*"):
            if not src.is_file():
                continue
            if "__pycache__" in src.parts or src.suffix == ".pyc" or src.name.startswith(".") and src.suffix == "":
                continue
            if suffixes and src.suffix.lower() not in suffixes:
                continue
            dest = CLEAN / folder / src.relative_to(src_root)
            dest.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(src, dest)
            count += 1

    with zipfile.ZipFile(ZIP, "w", zipfile.ZIP_DEFLATED) as z:
        for f in CLEAN.rglob("*"):
            if f.is_file():
                z.write(f, f.relative_to(CLEAN))

    total = sum(f.stat().st_size for f in CLEAN.rglob("*") if f.is_file())
    print(f"clean folder: {CLEAN}")
    print(f"files: {count + len(ROOT_FILES)}, size: {total/1e6:.2f} MB")
    print(f"zip: {ZIP} ({ZIP.stat().st_size/1e6:.2f} MB)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
