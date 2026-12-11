"""Re-extract the cached MSYS2 and qemu-ios archives (resumes a timed-out bootstrap)."""

from pathlib import Path
import sys, tempfile, tarfile

BUILD = Path(tempfile.gettempdir()) / "opencode" / "ios6box-build"
MSYS = BUILD / "msys64"
SRC = BUILD / "qemu-ios"


def extract(archive: Path, dest: Path, strip: int = 0) -> None:
    print(f"extracting {archive.name} ({archive.stat().st_size/1e6:.0f} MB) -> {dest}", flush=True)
    with tarfile.open(archive) as t:
        members = t.getmembers()
        print("  members:", len(members), "first:", members[0].name if members else "-", flush=True)
        for m in members:
            if strip:
                parts = m.name.split("/", strip)
                m.name = "/".join(parts[strip:])
                if not m.name:
                    continue
            if m.islnk() or m.issym():
                m.type = tarfile.DIRTYPE if m.isdir() else tarfile.REGTYPE
                continue
        if strip:
            members = [m for m in members if m.name]
        t.extractall(dest, members=members, filter="data")
    (dest / ".extracted").write_text(archive.name, encoding="utf-8")


def main() -> int:
    if (MSYS / "msys64").is_dir() and not (MSYS / "usr" / "bin" / "bash.exe").is_file():
        print("removing doubly-nested extraction", flush=True)
        import shutil
        shutil.rmtree(MSYS)
    extract(BUILD / "msys2-base.tar.xz", MSYS, strip=1)
    extract(BUILD / "qemu-ios.tar.gz", SRC, strip=1)
    print("bash:", (MSYS / "usr" / "bin" / "bash.exe").is_file(), flush=True)
    print("configure:", (SRC / "configure").is_file(), flush=True)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
