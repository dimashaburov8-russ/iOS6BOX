"""qemu-ios command-line builder and process manager."""

from __future__ import annotations

import os
import shutil
import subprocess
import sys
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

from .jailbreak import JailbreakPlan


def find_qemu(explicit: str | Path | None = None) -> Path | None:
    if explicit:
        p = Path(explicit)
        return p if p.is_file() else None
    if env := os.environ.get("IOS6BOX_QEMU"):
        p = Path(env)
        if p.is_file():
            return p
    candidates = ["qemu-system-arm", "qemu-system-arm.exe"]
    for c in candidates:
        found = shutil.which(c)
        if found:
            return Path(found)
    root = Path(__file__).resolve().parent.parent
    for rel in ("tools/qemu/qemu-system-arm.exe", "tools/qemu/bin/qemu-system-arm.exe", "tools/qemu/qemu-system-arm"):
        p = root / rel
        if p.is_file():
            return p
    return None


@dataclass
class DeviceBundle:
    """A device prepared once from an IPSW (FirmwareKit's `create` output)."""

    path: Path
    machine: str
    kboot: str = "kboot.bin"
    nand: str = "nand"
    nor: str = "nor.bin"
    ram_mib: int = 1536

    def validate(self) -> list[str]:
        missing = []
        for rel in (self.kboot, self.nand, self.nor):
            if not (self.path / rel).exists():
                missing.append(rel)
        return missing


@dataclass
class QemuConfig:
    qemu: Path
    device: DeviceBundle
    plan: JailbreakPlan
    display: str = "sdl"  # sdl | none | vnc
    vnc: str | None = None  # e.g. "127.0.0.1:5900"
    serial_log: Path | None = None
    monitor_socket: Path | None = None
    extra: list[str] = field(default_factory=list)

    def machine_options(self) -> str:
        opts = [
            f"kboot={self.device.path / self.device.kboot}",
            f"nand={self.device.path / self.device.nand}",
        ]
        nor = self.device.path / self.device.nor
        if nor.exists():
            opts.append(f"nor-rw={nor}")
        if self.plan.boot_args:
            opts.append(f"boot-args={self.plan.boot_args}")
        return ",".join(opts)

    def command(self) -> list[str]:
        cmd = [str(self.qemu), "-M", f"{self.device.machine},{self.machine_options()}"]
        cmd += ["-cpu", "max", "-m", f"{self.device.ram_mib}M"]
        if self.display == "sdl":
            cmd += ["-display", "sdl"]
        elif self.display == "vnc":
            cmd += ["-display", "none", "-vnc", self.vnc or ":0"]
        else:
            cmd += ["-display", "none"]
        if self.serial_log:
            self.serial_log.parent.mkdir(parents=True, exist_ok=True)
            cmd += ["-serial", f"file:{self.serial_log}"]
        else:
            cmd += ["-serial", "mon:stdio"]
        if self.monitor_socket:
            cmd += ["-qmp", f"unix:{self.monitor_socket},server,nowait"]
        cmd += self.extra
        return cmd

    def command_line(self) -> str:
        return " ".join(_quote(a) for a in self.command())


def _quote(arg: str) -> str:
    if not any(c in arg for c in ' \t"\''):
        return arg
    return '"' + arg.replace('"', '\\"') + '"'


@dataclass
class RunningVM:
    process: subprocess.Popen[bytes]
    config: QemuConfig

    def poll(self) -> int | None:
        return self.process.poll()

    def stop(self) -> None:
        if self.poll() is None:
            self.process.terminate()
            try:
                self.process.wait(timeout=10)
            except subprocess.TimeoutExpired:
                self.process.kill()

    def wait(self) -> int:
        return self.process.wait()


def launch(config: QemuConfig, *, background: bool = True) -> RunningVM:
    cmd = config.command()
    if background and sys.platform == "win32":
        flags = getattr(subprocess, "CREATE_NEW_PROCESS_GROUP", 0) | getattr(subprocess, "DETACHED_PROCESS", 0)
        proc = subprocess.Popen(cmd, stdout=subprocess.DEVNULL, stderr=subprocess.STDOUT, creationflags=flags)
    elif background:
        proc = subprocess.Popen(cmd, stdout=subprocess.DEVNULL, stderr=subprocess.STDOUT, start_new_session=True)
    else:
        proc = subprocess.Popen(cmd)
    return RunningVM(proc, config)


def describe(config: QemuConfig) -> dict[str, Any]:
    return {
        "qemu": str(config.qemu),
        "machine": config.device.machine,
        "boot_args": config.plan.boot_args,
        "display": config.display,
        "command": config.command(),
    }
