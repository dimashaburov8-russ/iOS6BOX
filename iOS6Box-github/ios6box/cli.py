"""Command-line interface for iOS6Box."""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Any

from . import __version__
from . import catalog, device, ipsw, jailbreak, qemu

ROOT = Path(__file__).resolve().parent.parent


def _print(data: Any) -> None:
    print(json.dumps(data, indent=2, ensure_ascii=False))


def _parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(
        prog="ios6box",
        description="iOS 6 appliance based on qemu-ios (bring your own IPSW).",
    )
    p.add_argument("--version", action="version", version=f"ios6box {__version__}")
    sub = p.add_subparsers(dest="command", required=True)

    sub.add_parser("list", help="list embedded iOS 6 firmware entries")

    ident = sub.add_parser("identify", help="identify an IPSW by SHA-1")
    ident.add_argument("ipsw")

    prep = sub.add_parser("prepare", help="create/validate a device bundle from an IPSW")
    prep.add_argument("ipsw")
    prep.add_argument("--firmwarekit", help="path to the firmwarekit executable")
    prep.add_argument("--import-bundle", help="copy an already prepared bundle instead of building one")

    jb = sub.add_parser("jailbreak", help="write a jailbreak plan for a firmware")
    jb.add_argument("entry", help="catalog id, e.g. n88ap-10B141")
    jb.add_argument("--cydia", help="path to a Cydia IPA (user supplied)")
    jb.add_argument("--legacy", action="store_true", help="use amfi_get_out_of_my_way instead")

    dec = sub.add_parser("decrypt", help="decrypt one IPSW component into build/<entry>/")
    dec.add_argument("ipsw")
    dec.add_argument("component", help="kernelcache, iBoot, LLB, DeviceTree, ...")

    run = sub.add_parser("run", help="boot the prepared device")
    run.add_argument("entry")
    run.add_argument("--display", choices=("sdl", "none", "vnc"), default="sdl")
    run.add_argument("--vnc", default=":0", help="VNC address when --display vnc")
    run.add_argument("--qemu", help="path to qemu-system-arm")
    run.add_argument("--foreground", action="store_true", help="do not detach the QEMU process")
    run.add_argument("--stock", action="store_true", help="boot without jailbreak boot arguments")

    sub.add_parser("gui", help="open the appliance-style activator window")
    sub.add_parser("fetch-catalog", help="download the upstream catalogue needed by firmwarekit")

    st = sub.add_parser("status", help="show the state of a firmware or all firmware")
    st.add_argument("entry", nargs="?")

    return p


def cmd_list(_: argparse.Namespace) -> int:
    for e in catalog.all_entries():
        print(catalog.format_entry(e))
    return 0


def cmd_identify(args: argparse.Namespace) -> int:
    e = catalog.identify(args.ipsw)
    if not e:
        guesses = catalog.guess(args.ipsw)
        print("unknown firmware: SHA-1 does not match an embedded entry")
        for g in guesses:
            print("  maybe:", catalog.format_entry(g))
        return 1
    _print(e)
    return 0


def cmd_prepare(args: argparse.Namespace) -> int:
    if args.import_bundle:
        result = device.register_bundle(ROOT, _entry_id(args.ipsw), args.import_bundle)
    else:
        result = device.prepare(args.ipsw, ROOT, firmwarekit=args.firmwarekit)
    _print({"bundle": str(result.bundle.path), "method": result.method, "output": result.output})
    return 0


def _entry_id(ref: str) -> str:
    e = catalog.parse_entry_ref(ref)
    if not e:
        raise SystemExit(f"unknown firmware id: {ref}")
    return e["id"]


def _load_plan(entry_id: str) -> jailbreak.JailbreakPlan:
    path = device.bundle_dir(ROOT, entry_id) / "jailbreak.json"
    if not path.is_file():
        raise SystemExit(f"no jailbreak plan at {path}; run `ios6box jailbreak {entry_id}` first")
    return jailbreak.load_plan(path)


def cmd_jailbreak(args: argparse.Namespace) -> int:
    e = catalog.by_id(_entry_id(args.entry))
    assert e
    plan = jailbreak.make_plan(e, cydia_ipa=args.cydia, legacy=args.legacy)
    out = jailbreak.write_plan(plan, device.bundle_dir(ROOT, e["id"]))
    _print({"plan": str(out), **jailbreak.status(plan), "install_cydia": jailbreak.install_cydia_command(plan)})
    return 0


def cmd_decrypt(args: argparse.Namespace) -> int:
    e = catalog.identify(args.ipsw)
    if not e:
        raise SystemExit("unrecognised IPSW; run `identify` first")
    out = ROOT / "build" / e["id"]
    with ipsw.IPSW(args.ipsw) as fw:
        result = ipsw.decrypt_component(fw, e, args.component, out)
    _print({"entry": e["id"], "component": args.component, "output": str(result), "bytes": result.stat().st_size})
    return 0


def cmd_run(args: argparse.Namespace) -> int:
    e = catalog.by_id(_entry_id(args.entry))
    assert e
    bundle = device.DeviceBundle(
        device.bundle_dir(ROOT, e["id"]), e["machine"], ram_mib=e["recipe"]["system_mib"]
    )
    if missing := bundle.validate():
        raise SystemExit("device bundle is incomplete, missing: " + ", ".join(missing))

    exe = qemu.find_qemu(args.qemu)
    if not exe:
        raise SystemExit(
            "qemu-system-arm not found. Build qemu-ios (docs/BUILD-QEMU-WINDOWS.md) "
            "or set IOS6BOX_QEMU / pass --qemu."
        )

    if args.stock:
        plan = jailbreak.JailbreakPlan(entry_id=e["id"], machine=e["machine"], boot_args="")
    else:
        plan = _load_plan(e["id"])

    log = ROOT / "logs" / f"{e['id']}-serial.log"
    cfg = qemu.QemuConfig(
        qemu=exe,
        device=bundle,
        plan=plan,
        display=args.display,
        vnc=args.vnc,
        serial_log=log if args.display != "sdl" else None,
    )
    print("Launching:", cfg.command_line(), flush=True)
    vm = qemu.launch(cfg, background=not args.foreground)
    if args.foreground:
        return vm.wait()
    print(f"QEMU started (pid {vm.process.pid}). Serial log: {log}")
    if args.display == "vnc":
        print(f"Connect a VNC viewer to {args.vnc}")
    return 0


def cmd_status(args: argparse.Namespace) -> int:
    entries = [catalog.by_id(_entry_id(args.entry))] if args.entry else catalog.all_entries()
    out = []
    for e in entries:
        if not e:
            continue
        b = device.DeviceBundle(device.bundle_dir(ROOT, e["id"]), e["machine"])
        plan_path = device.bundle_dir(ROOT, e["id"]) / "jailbreak.json"
        out.append(
            {
                "entry": e["id"],
                "ios": e["version"],
                "device_bundle": b.path.is_dir(),
                "missing": b.validate(),
                "jailbreak_plan": plan_path.is_file(),
            }
        )
    _print(out)
    return 0


def cmd_gui(_: argparse.Namespace) -> int:
    from .gui import main as gui_main

    gui_main()
    return 0


def cmd_fetch_catalog(_: argparse.Namespace) -> int:
    import importlib.util

    path = ROOT / "tools" / "fetch_catalog.py"
    spec = importlib.util.spec_from_file_location("fetch_catalog", path)
    assert spec and spec.loader
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod.main()


COMMANDS = {
    "list": cmd_list,
    "identify": cmd_identify,
    "prepare": cmd_prepare,
    "jailbreak": cmd_jailbreak,
    "decrypt": cmd_decrypt,
    "run": cmd_run,
    "status": cmd_status,
    "gui": cmd_gui,
    "fetch-catalog": cmd_fetch_catalog,
}


def main(argv: list[str] | None = None) -> int:
    args = _parser().parse_args(argv)
    try:
        return COMMANDS[args.command](args)
    except (ValueError, FileNotFoundError, RuntimeError, ipsw.FirmwareError) as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
