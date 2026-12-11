"""Firmware catalogue lookup."""

from __future__ import annotations

import hashlib
from pathlib import Path
from typing import Any

from .catalog_data import CATALOG


def all_entries() -> list[dict[str, Any]]:
    return list(CATALOG["entries"])


def by_id(entry_id: str) -> dict[str, Any] | None:
    for e in CATALOG["entries"]:
        if e["id"].lower() == entry_id.lower():
            return e
    return None


def sha1_file(path: str | Path, chunk: int = 1 << 20) -> str:
    h = hashlib.sha1()
    with open(path, "rb") as f:
        while block := f.read(chunk):
            h.update(block)
    return h.hexdigest()


def identify(path: str | Path, *, verify: bool = True) -> dict[str, Any] | None:
    """Identify an IPSW by its SHA-1. Returns the catalogue entry or None."""
    digest = sha1_file(path)
    for e in CATALOG["entries"]:
        if e["sha1"] == digest:
            return e
    if not verify:
        return None
    return None


def guess(path: str | Path) -> list[dict[str, Any]]:
    """Fallback: guess from the IPSW file name (product + build)."""
    name = Path(path).name.lower()
    found = []
    for e in CATALOG["entries"]:
        if e["product"].lower() in name and e["build"].lower() in name:
            found.append(e)
    return found


def format_entry(e: dict[str, Any]) -> str:
    return (
        f"{e['id']:>16}  iOS {e['version']:<5} ({e['build']})  "
        f"{e['product']:<10} -> -M {e['machine']}  [{e['status']}]"
    )


def parse_entry_ref(ref: str) -> dict[str, Any] | None:
    """Accept a catalogue id, 'product/version/build' or an IPSW file name."""
    if e := by_id(ref):
        return e
    low = ref.strip().lower()
    matches = [
        e for e in CATALOG["entries"]
        if e["product"].lower() in low and e["build"].lower() in low
    ]
    return matches[0] if len(matches) == 1 else None
