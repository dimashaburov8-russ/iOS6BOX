"""Minimal dependency-free AES-128 CBC decryption.

Used for IMG3 payloads (the iPad/iPhone boot chain). If the optional
`cryptography` package is installed it is used instead, otherwise the pure
Python implementation below is used. No encryption is provided: this module
exists only to decrypt a firmware the user already owns.

AES is implemented from the spec (GF(2^8) arithmetic, not hardcoded tables),
which keeps the code short and easy to audit. It is NOT constant-time and is
not suitable for protecting secrets.
"""

from __future__ import annotations

from functools import lru_cache


def _gmul(a: int, b: int) -> int:
    p = 0
    for _ in range(8):
        if b & 1:
            p ^= a
        hi = a & 0x80
        a = (a << 1) & 0xFF
        if hi:
            a ^= 0x1B
        b >>= 1
    return p


@lru_cache(maxsize=256)
def _inv(x: int) -> int:
    if x == 0:
        return 0
    for i in range(1, 256):
        if _gmul(x, i) == 1:
            return i
    raise AssertionError("no multiplicative inverse")


@lru_cache(maxsize=1)
def _tables() -> tuple[list[int], list[int]]:
    sbox = []
    for x in range(256):
        y = _inv(x)
        s = y
        for _ in range(4):
            s = ((s << 1) | (s >> 7)) & 0xFF
            y ^= s
        sbox.append(y ^ 0x63)
    inv_sbox = [0] * 256
    for i, v in enumerate(sbox):
        inv_sbox[v] = i
    return sbox, inv_sbox


_RCON = [0x00, 0x01, 0x02, 0x04, 0x08, 0x10, 0x20, 0x40, 0x80, 0x1B, 0x36]


def _expand_key(key: bytes) -> list[bytes]:
    if len(key) != 16:
        raise ValueError("only AES-128 keys are supported by the pure Python backend")
    sbox, _ = _tables()
    w = [list(key[i * 4 : i * 4 + 4]) for i in range(4)]
    for i in range(4, 44):
        t = w[i - 1][:]
        if i % 4 == 0:
            t = t[1:] + t[:1]
            t = [sbox[b] for b in t]
            t[0] ^= _RCON[i // 4]
        w.append([w[i - 4][j] ^ t[j] for j in range(4)])
    return [bytes(b for word in w[r * 4 : r * 4 + 4] for b in word) for r in range(11)]


def _add_round_key(state: list[int], rk: bytes) -> None:
    for i in range(16):
        state[i] ^= rk[i]


def _inv_shift_rows(s: list[int]) -> None:
    old = s[:]
    for c in range(4):
        for r in range(4):
            s[4 * c + r] = old[4 * ((c - r) % 4) + r]


def _decrypt_block(block: bytes, rk: list[bytes]) -> bytes:
    _, inv_sbox = _tables()
    s = list(block)
    _add_round_key(s, rk[10])
    for rnd in range(9, 0, -1):
        _inv_shift_rows(s)
        s = [inv_sbox[b] for b in s]
        _add_round_key(s, rk[rnd])
        for c in range(4):
            i = 4 * c
            a0, a1, a2, a3 = s[i : i + 4]
            s[i] = _gmul(a0, 14) ^ _gmul(a1, 11) ^ _gmul(a2, 13) ^ _gmul(a3, 9)
            s[i + 1] = _gmul(a0, 9) ^ _gmul(a1, 14) ^ _gmul(a2, 11) ^ _gmul(a3, 13)
            s[i + 2] = _gmul(a0, 13) ^ _gmul(a1, 9) ^ _gmul(a2, 14) ^ _gmul(a3, 11)
            s[i + 3] = _gmul(a0, 11) ^ _gmul(a1, 13) ^ _gmul(a2, 9) ^ _gmul(a3, 14)
    _inv_shift_rows(s)
    s = [inv_sbox[b] for b in s]
    _add_round_key(s, rk[0])
    return bytes(s)


def _encrypt_block(block: bytes, rk: list[bytes]) -> bytes:
    sbox, _ = _tables()
    s = list(block)
    _add_round_key(s, rk[0])
    for rnd in range(1, 10):
        s = [sbox[b] for b in s]
        old = s[:]
        for c in range(4):
            for r in range(4):
                s[4 * c + r] = old[4 * ((c + r) % 4) + r]
        for c in range(4):
            i = 4 * c
            a0, a1, a2, a3 = s[i : i + 4]
            s[i] = _gmul(a0, 2) ^ _gmul(a1, 3) ^ a2 ^ a3
            s[i + 1] = a0 ^ _gmul(a1, 2) ^ _gmul(a2, 3) ^ a3
            s[i + 2] = a0 ^ a1 ^ _gmul(a2, 2) ^ _gmul(a3, 3)
            s[i + 3] = _gmul(a0, 3) ^ a1 ^ a2 ^ _gmul(a3, 2)
        _add_round_key(s, rk[rnd])
    s = [sbox[b] for b in s]
    old = s[:]
    for c in range(4):
        for r in range(4):
            s[4 * c + r] = old[4 * ((c + r) % 4) + r]
    _add_round_key(s, rk[10])
    return bytes(s)


def cbc_encrypt(data: bytes, key: bytes, iv: bytes | None = None) -> bytes:
    """Used by the test fixtures to build synthetic IMG3s; not used at runtime."""
    if len(data) % 16 or len(key) != 16:
        raise ValueError("bad length")
    iv = iv or bytes(16)
    rk = _expand_key(key)
    prev = iv
    out = bytearray()
    for off in range(0, len(data), 16):
        block = bytes(a ^ b for a, b in zip(data[off : off + 16], prev))
        prev = _encrypt_block(block, rk)
        out.extend(prev)
    return bytes(out)


def cbc_decrypt(data: bytes, key: bytes, iv: bytes | None = None) -> bytes:
    """Decrypt AES-128-CBC without padding. `data` must be a multiple of 16."""
    if len(data) % 16:
        raise ValueError("ciphertext length must be a multiple of 16")
    if len(key) != 16:
        raise ValueError("key must be 16 bytes")
    iv = iv or bytes(16)
    if len(iv) != 16:
        raise ValueError("iv must be 16 bytes")
    if not data:
        return b""
    try:
        from cryptography.hazmat.primitives.ciphers import Cipher, algorithms, modes

        dec = Cipher(algorithms.AES(key), modes.CBC(iv)).decryptor()
        return dec.update(data) + dec.finalize()
    except ImportError:
        pass
    rk = _expand_key(key)
    prev = iv
    out = bytearray()
    for off in range(0, len(data), 16):
        block = data[off : off + 16]
        out.extend(a ^ b for a, b in zip(_decrypt_block(block, rk), prev))
        prev = block
    return bytes(out)
