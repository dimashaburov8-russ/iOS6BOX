"""Device preparation.

A "device bundle" is the directory FirmwareKit produces from an IPSW:
kboot.bin, nand/, nor.bin, plus identity files. qemu-ios boots that bundle;
it does not boot an IPSW directly.

On macOS this module calls the real `firmwarekit create` from Light Touch.
On Windows there is no supported FirmwareKit build, so the bundle must be
prepared once elsewhere (or supplied by the user) and then placed under
`devices/<entry-id>/`. This module validates and registers it.
"""

from __future__ import annotations

import json
import os
import shutil
import subprocess
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from .catalog import by_id, identify
from .qemu import DeviceBundle


@dataclass
class PrepareResult:
    bundle: DeviceBundle
    method: str
    output: str


def find_firmwarekit(explicit: str | None = None) -> str | None:
    if explicit:
        return explicit if Path(explicit).is_file() else None
    if env := os.environ.get("IOS6BOX_FIRMWAREKIT"):
        return env
    return shutil.which("firmwarekit")


def bundle_dir(root: str | Path, entry_id: str) -> Path:
    return Path(root) / "devices" / entry_id


def prepare(
    ipsw: str | Path,
    root: str | Path,
    *,
    entry_id: str | None = None,
    firmwarekit: str | None = None,
    allow_existing: bool = True,
) -> PrepareResult:
    """Identify the IPSW and create/validate its device bundle."""
    entry = by_id(entry_id) if entry_id else identify(ipsw)
    if not entry:
        raise ValueError("unrecognised IPSW: SHA-1 does not match any embedded iOS 6 build")
    out = bundle_dir(root, entry["id"])
    bundle = DeviceBundle(out, entry["machine"], ram_mib=entry["recipe"]["system_mib"])

    if allow_existing and not bundle.validate():
        return PrepareResult(bundle, "existing", "device bundle already present")

    tool = find_firmwarekit(firmwarekit)
    if not tool:
        raise RuntimeError(
            "firmwarekit is not available. On macOS install Light Touch / build its FirmwareKit "
            "package; on Windows copy an already prepared bundle into " + str(out)
        )
    out.parent.mkdir(parents=True, exist_ok=True)
    cmd = [tool, "create", "--catalog", str(_catalog_path()), "--id", entry["id"], "--ipsw", str(ipsw), "--out", str(out)]
    proc = subprocess.run(cmd, capture_output=True, text=True)
    if proc.returncode:
        raise RuntimeError(f"firmwarekit failed:\n{proc.stderr}")
    return PrepareResult(bundle, "firmwarekit", proc.stdout)


def _catalog_path() -> Path:
    return Path(__file__).resolve().parent.parent / "tools" / "firmware-catalog.json"


def register_bundle(root: str | Path, entry_id: str, source: str | Path, *, machine: str | None = None) -> PrepareResult:
    """Copy a prepared bundle (from macOS or a trusted source) into this installation."""
    entry = by_id(entry_id)
    if not entry:
        raise ValueError(f"unknown firmware id {entry_id}")
    src = Path(source)
    if not src.is_dir():
        raise FileNotFoundError(src)
    out = bundle_dir(root, entry_id)
    if out.exists():
        shutil.rmtree(out)
    shutil.copytree(src, out)
    bundle = DeviceBundle(out, machine or entry["machine"], ram_mib=entry["recipe"]["system_mib"])
    return PrepareResult(bundle, "imported", f"imported {src} -> {out}")


def describe_bundle(bundle: DeviceBundle) -> dict[str, Any]:
    return {
        "path": str(bundle.path),
        "machine": bundle.machine,
        "missing": bundle.validate(),
        "files": sorted(p.name for p in bundle.path.iterdir()) if bundle.path.is_dir() else [],
    }
