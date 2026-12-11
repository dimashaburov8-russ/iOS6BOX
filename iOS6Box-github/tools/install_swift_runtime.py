"""Copy the Swift 6.2.4 runtime DLLs next to the CI-built firmwarekit.exe."""

from pathlib import Path
import shutil

BIN = Path("C:/Users/Admin/AppData/Local/Programs/Swift/Runtimes/6.2.4/usr/bin")
OUT = Path(__file__).resolve().parent / "firmwarekit"


def main() -> int:
    OUT.mkdir(parents=True, exist_ok=True)
    for dll in OUT.glob("*.dll"):
        dll.unlink()
    n = 0
    for dll in BIN.glob("*.dll"):
        shutil.copy2(dll, OUT / dll.name)
        n += 1
    print(f"copied {n} Swift 6.2.4 runtime DLLs into {OUT}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
