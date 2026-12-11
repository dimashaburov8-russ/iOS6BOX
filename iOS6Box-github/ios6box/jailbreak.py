"""Jailbreak layer for the emulated iOS 6 device.

Two independent things make up the "jailbreak" here:

1. Kernel boot arguments. qemu-ios can hand an arbitrary command line to the
   kernel (`-M ...,boot-args=`). The standard emulator arguments disable AMFI
   signature enforcement and code signing, so unsigned/ad-hoc binaries run.
   No kernelcache binary patch is required on these builds.
2. AppSync + Cydia. AppSync is part of the prepared device (qemu-ios injects
   it into installd). Cydia itself is an app the user supplies as an IPA; we
   validate it and tell the launcher how to install it through
   installation_proxy on the emulated USB bridge.

This module deliberately does not ship, download or generate any Apple or
Cydia code. It wires together what the user already owns.
"""

from __future__ import annotations

import json
import zipfile
from dataclasses import asdict, dataclass, field
from pathlib import Path
from typing import Any

BASE_BOOT_ARGS = "amfi_allow_any_signature=1 cs_enforcement_disable=1"
LEGACY_BOOT_ARGS = "amfi_get_out_of_my_way=1 cs_enforcement_disable=1"


@dataclass
class JailbreakPlan:
    entry_id: str
    machine: str
    boot_args: str = BASE_BOOT_ARGS
    appsync: bool = True
    cydia_ipa: str | None = None
    skip_activation: bool = True
    notes: list[str] = field(default_factory=list)

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


def validate_boot_args(args: str) -> str:
    """qemu-ios passes the string through an iBoot snprintf of 0x100 bytes."""
    if len(args) == 0:
        return args
    if len(args) + args.count("%") > 255:
        raise ValueError("boot-args is limited to 255 bytes (% counts twice)")
    if any(ord(c) < 0x20 or ord(c) > 0x7E for c in args):
        raise ValueError("boot-args must be printable ASCII")
    return args


def make_plan(entry: dict[str, Any], *, cydia_ipa: str | Path | None = None, legacy: bool = False) -> JailbreakPlan:
    args = LEGACY_BOOT_ARGS if legacy else BASE_BOOT_ARGS
    plan = JailbreakPlan(
        entry_id=entry["id"],
        machine=entry["machine"],
        boot_args=validate_boot_args(args),
        cydia_ipa=str(Path(cydia_ipa).resolve()) if cydia_ipa else None,
    )
    if legacy:
        plan.notes.append("legacy AMFI boot-arg used; prefer amfi_allow_any_signature on iOS 6")
    if not cydia_ipa:
        plan.notes.append("no Cydia IPA supplied: the device will be jailbroken but Cydia is not installed")
    return plan


def validate_ipa(path: str | Path) -> dict[str, Any]:
    """Check that a file is an IPA with exactly one app bundle and an Info.plist."""
    p = Path(path)
    if not p.is_file():
        raise FileNotFoundError(p)
    if p.suffix.lower() != ".ipa":
        raise ValueError("Cydia payload must be an .ipa file")
    with zipfile.ZipFile(p) as z:
        names = [n for n in z.namelist() if not n.endswith("/")]
        apps = [n.split("/")[1] for n in names if n.startswith("Payload/") and n.count("/") >= 2]
        bundles = sorted(set(apps))
        if len(bundles) != 1:
            raise ValueError(f"expected one app bundle in Payload/, found {bundles}")
        plist = f"Payload/{bundles[0]}/Info.plist"
        if plist not in names:
            raise ValueError(f"missing {plist}")
        return {"path": str(p.resolve()), "bundle": bundles[0], "size": p.stat().st_size}


def write_plan(plan: JailbreakPlan, out_dir: str | Path) -> Path:
    out = Path(out_dir)
    out.mkdir(parents=True, exist_ok=True)
    path = out / "jailbreak.json"
    path.write_text(json.dumps(plan.to_dict(), indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    return path


def load_plan(path: str | Path) -> JailbreakPlan:
    data = json.loads(Path(path).read_text(encoding="utf-8"))
    return JailbreakPlan(**data)


def install_cydia_command(plan: JailbreakPlan) -> str:
    """Host-side command that installs the supplied IPA into the running device.

    The emulated USB bridge exposes usbmux/AFC, so libimobiledevice tools work
    unchanged. The command is printed rather than executed: installing an app
    requires a running device, and the tool is supplied by the host, not us.
    """
    if not plan.cydia_ipa:
        return "(no Cydia IPA configured)"
    return f'ideviceinstaller -i "{plan.cydia_ipa}"'


def status(plan: JailbreakPlan) -> dict[str, Any]:
    ipa = Path(plan.cydia_ipa) if plan.cydia_ipa else None
    return {
        "entry": plan.entry_id,
        "machine": plan.machine,
        "boot_args": plan.boot_args,
        "appsync": plan.appsync,
        "cydia_ipa_present": bool(ipa and ipa.is_file()),
        "cydia_ipa_valid": bool(ipa and ipa.is_file() and _valid(ipa)),
        "skip_activation": plan.skip_activation,
        "notes": plan.notes,
    }


def _valid(path: Path) -> bool:
    try:
        validate_ipa(path)
        return True
    except Exception:
        return False
