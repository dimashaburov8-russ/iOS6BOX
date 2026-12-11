"""IPSW / IMG3 helpers.

Everything here operates on a firmware the caller already possesses. Nothing
is downloaded and no Apple firmware is bundled with this project.

IMG3 layout (as used by Apple's 3.x/4.x/5.x/6.x boot chain):

    header (0x14): magic "3gmI", fullSize, sizeNoPack, sigCheckArea, ident
    tags:          magic, total, datalen, data...  (all little endian)

The DATA tag's bytes are AES-128-CBC encrypted with the IV/key published for
that exact build; the last partial block is encrypted into the tag padding.
"""

from __future__ import annotations

import struct
import zipfile
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from .aes import cbc_decrypt
from .catalog import identify


@dataclass(frozen=True)
class Img3Tag:
    magic: str
    offset: int
    total: int
    data_length: int

    @property
    def data_offset(self) -> int:
        return self.offset + 12


class FirmwareError(Exception):
    pass


def img3_tags(blob: bytes) -> list[Img3Tag]:
    if len(blob) < 0x14 or blob[:4] != b"3gmI":
        raise FirmwareError("not an IMG3 container")
    full, _size_no_pack, _sig, _ident = struct.unpack_from("<4I", blob, 4)
    if full < 0x14 or full > len(blob):
        raise FirmwareError(f"bad IMG3 fullSize {full} (file is {len(blob)} bytes)")
    tags: list[Img3Tag] = []
    off = 0x14
    end = full
    while off + 12 <= end:
        magic = blob[off : off + 4][::-1].decode("ascii", errors="replace")
        total, dlen = struct.unpack_from("<2I", blob, off + 4)
        if total == 0:
            break
        if total < 12 or dlen > total - 12 or off + total > end:
            raise FirmwareError(f"bad IMG3 tag {magic} at {off:#x}")
        tags.append(Img3Tag(magic, off, total, dlen))
        off += total
    return tags


def img3_payload(blob: bytes) -> bytes:
    data_tags = [t for t in img3_tags(blob) if t.magic == "DATA"]
    if not data_tags:
        raise FirmwareError("IMG3 has no DATA tag")
    t = data_tags[-1]
    return blob[t.data_offset : t.data_offset + t.data_length]


def img3_decrypt(blob: bytes, iv: bytes, key: bytes, *, plain_tail: bool = False) -> bytes:
    """Decrypt an IMG3 DATA tag. IV is the one published in the catalog."""
    tags = [t for t in img3_tags(blob) if t.magic == "DATA"]
    if not tags:
        raise FirmwareError("IMG3 has no DATA tag")
    t = tags[-1]
    start, dlen = t.data_offset, t.data_length
    if plain_tail:
        n = dlen & ~15
        end = start + n
        if end > len(blob):
            raise FirmwareError("IMG3 DATA runs past the file")
        return cbc_decrypt(blob[start:end], key, iv) + blob[end : start + dlen]
    n = (dlen + 15) & ~15
    end = start + n
    if end > len(blob):
        raise FirmwareError("IMG3 DATA padding runs past the file")
    return cbc_decrypt(blob[start:end], key, iv)[:dlen]


def lzss_decompress(src: bytes, *, window_fill: int = 0x20) -> bytes:
    """Apple LZSS: 4 KiB window, 18-byte matches, LSB-first flag bytes."""
    ring = bytearray([window_fill] * 4096)
    r = 4096 - 18
    out = bytearray()
    flags = 0
    i = 0
    while i < len(src):
        flags >>= 1
        if not flags & 0x100:
            flags = src[i] | 0xFF00
            i += 1
        if flags & 1 and i < len(src):
            c = src[i]
            i += 1
            out.append(c)
            ring[r] = c
            r = (r + 1) & 0xFFF
        elif not flags & 1 and i + 1 < len(src):
            pos = src[i] | ((src[i + 1] & 0xF0) << 4)
            n = (src[i + 1] & 0x0F) + 3
            i += 2
            for k in range(n):
                c = ring[(pos + k) & 0xFFF]
                out.append(c)
                ring[r] = c
                r = (r + 1) & 0xFFF
        else:
            break
    return bytes(out)


def adler32(data: bytes) -> int:
    a, b = 1, 0
    for i in range(0, len(data), 5552):
        for byte in data[i : i + 5552]:
            a += byte
            b += a
        a %= 65521
        b %= 65521
    return (b << 16) | a


def complzss(payload: bytes) -> bytes:
    """Unwrap the 0x180-byte complzss header and decompress a kernelcache."""
    if payload[:8] != b"complzss":
        raise FirmwareError("not a complzss kernelcache")
    adler, ulen, clen = struct.unpack_from(">3I", payload, 8)
    body = payload[0x180 : 0x180 + clen]
    out = lzss_decompress(body)
    if len(out) != ulen or adler32(out) != adler:
        raise FirmwareError("kernelcache checksum mismatch")
    return out


class IPSW:
    def __init__(self, path: str | Path):
        self.path = Path(path)
        if not self.path.is_file():
            raise FileNotFoundError(self.path)
        self._zip: zipfile.ZipFile | None = None

    def __enter__(self) -> "IPSW":
        self._zip = zipfile.ZipFile(self.path)
        return self

    def __exit__(self, *_: object) -> None:
        if self._zip:
            self._zip.close()
            self._zip = None

    @property
    def zip(self) -> zipfile.ZipFile:
        if self._zip is None:
            raise RuntimeError("IPSW used outside of a with block")
        return self._zip

    def names(self) -> list[str]:
        return self.zip.namelist()

    def find(self, *, suffix: str | None = None, contains: str | None = None) -> list[str]:
        out = []
        for n in self.names():
            low = n.lower()
            if suffix and not low.endswith(suffix.lower()):
                continue
            if contains and contains.lower() not in low:
                continue
            out.append(n)
        return out

    def read(self, name: str) -> bytes:
        return self.zip.read(name)

    def identify(self) -> dict[str, Any] | None:
        return identify(self.path)


def key_for(entry: dict[str, Any], *, name: str | None = None, path: str | None = None) -> dict[str, str] | None:
    keys = entry.get("keys", {})
    if name and name in keys:
        return keys[name]
    if path:
        base = Path(path).name.lower()
        for k in keys.values():
            if k.get("file", "").lower() == base:
                return k
    return None


def decrypt_component(
    ipsw: IPSW,
    entry: dict[str, Any],
    component: str,
    out_dir: str | Path,
    *,
    plain_tail: bool = False,
) -> Path:
    """Decrypt one named component into `out_dir`; return the output path."""
    key = key_for(entry, name=component)
    if not key:
        raise FirmwareError(f"no published key for {component} in {entry['id']}")
    candidates = [n for n in ipsw.names() if Path(n).name.lower() == key["file"].lower()]
    if not candidates:
        raise FirmwareError(f"IPSW does not contain {key['file']}")
    blob = ipsw.read(candidates[0])
    if blob[:4] != b"3gmI":
        raise FirmwareError(f"{key['file']} is not an encrypted IMG3")
    iv = bytes.fromhex(key["iv"]) if key.get("iv") else bytes(16)
    raw = img3_decrypt(blob, iv, bytes.fromhex(key["key"]), plain_tail=plain_tail)
    if component == "kernelcache":
        raw = complzss(raw)
        out = Path(out_dir) / "kernelcache.mach"
    else:
        out = Path(out_dir) / f"{component}.bin"
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_bytes(raw)
    return out
