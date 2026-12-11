import struct
import sys
import tempfile
import unittest
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from ios6box import aes, catalog, ipsw, jailbreak, qemu  # noqa: E402


def make_img3(plaintext: bytes, iv: bytes, key: bytes, *, plain_tail: bool = False) -> bytes:
    padded = plaintext + bytes((-len(plaintext)) % 16)
    cipher = aes.cbc_encrypt(padded, key, iv)
    body = plaintext if plain_tail else cipher
    if plain_tail:
        body = cipher[: len(plaintext) & ~15] + plaintext[len(plaintext) & ~15 :]
    tag = b"ATAD" + struct.pack("<2I", 12 + len(body), len(plaintext)) + body
    total = 0x14 + len(tag)
    return b"3gmI" + struct.pack("<4I", total, len(plaintext), 0, 0) + tag


class AesTests(unittest.TestCase):
    def test_nist_vector(self):
        key = bytes(range(16))
        ct = bytes.fromhex("69c4e0d86a7b0430d8cdb78070b4c55a")
        self.assertEqual(aes.cbc_decrypt(ct, key, bytes(16)).hex(), "00112233445566778899aabbccddeeff")

    def test_cbc_roundtrip(self):
        key = bytes(range(16, 32))
        iv = bytes(range(16))
        data = bytes(range(64))
        self.assertEqual(aes.cbc_decrypt(aes.cbc_encrypt(data, key, iv), key, iv), data)


class Img3Tests(unittest.TestCase):
    def setUp(self):
        self.iv = bytes(range(16))
        self.key = bytes(range(16, 32))

    def test_tag_parsing(self):
        blob = make_img3(b"hello world", self.iv, self.key)
        tags = ipsw.img3_tags(blob)
        self.assertEqual(len(tags), 1)
        self.assertEqual(tags[0].magic, "DATA")
        self.assertEqual(tags[0].data_length, 11)

    def test_decrypt_partial_block_in_padding(self):
        plain = b"a kernelcache of 23 bytes"
        blob = make_img3(plain, self.iv, self.key)
        self.assertEqual(ipsw.img3_decrypt(blob, self.iv, self.key), plain)

    def test_decrypt_plain_tail(self):
        plain = b"a 2.x image of 21 bytes"
        blob = make_img3(plain, self.iv, self.key, plain_tail=True)
        self.assertEqual(ipsw.img3_decrypt(blob, self.iv, self.key, plain_tail=True), plain)

    def test_rejects_non_img3(self):
        with self.assertRaises(ipsw.FirmwareError):
            ipsw.img3_tags(b"not an image")


class LzssTests(unittest.TestCase):
    def test_literals_roundtrip(self):
        # Flags byte 0xff means "8 literals follow"; 0x00 means "8 matches".
        src = bytearray([0xFF]) + b"abcdefgh" + bytearray([0xFF]) + b"ijklmnop"
        self.assertEqual(ipsw.lzss_decompress(bytes(src)), b"abcdefghijklmnop")

    def test_complzss_rejects_bad_header(self):
        with self.assertRaises(ipsw.FirmwareError):
            ipsw.complzss(b"x" * 0x180)

    def test_complzss_roundtrip(self):
        raw = b"hello lzss world"
        flags = 0
        body = bytearray()
        for i in range(0, len(raw), 8):
            chunk = raw[i : i + 8]
            body.append(0xFF)
            body.extend(chunk)
        payload = bytearray(b"complzss")
        payload += struct.pack(">3I", ipsw.adler32(raw), len(raw), len(body))
        payload += bytes(0x180 - len(payload))
        payload += body
        self.assertEqual(ipsw.complzss(bytes(payload)), raw)


class CatalogTests(unittest.TestCase):
    def test_ios6_entries(self):
        entries = catalog.all_entries()
        self.assertGreaterEqual(len(entries), 4)
        self.assertTrue(all(e["version"].startswith("6.") for e in entries))
        self.assertTrue(all(e["machine"] for e in entries))

    def test_lookup(self):
        e = catalog.by_id("n88ap-10B141")
        self.assertEqual(e["machine"], "n88")
        self.assertEqual(e["version"], "6.1")

    def test_ipsw_identify(self):
        with tempfile.TemporaryDirectory() as d:
            p = Path(d) / "iPhone2,1_6.1_10B141_Restore.ipsw"
            p.write_bytes(b"not a real ipsw")
            # identification is SHA-1 based; a fake file must not match
            self.assertIsNone(catalog.identify(p))
            self.assertTrue(catalog.guess(p))


class JailbreakTests(unittest.TestCase):
    def test_plan(self):
        e = catalog.by_id("n88ap-10B141")
        plan = jailbreak.make_plan(e)
        self.assertIn("amfi_allow_any_signature=1", plan.boot_args)
        self.assertTrue(plan.appsync)
        self.assertTrue(plan.skip_activation)

    def test_boot_args_limit(self):
        with self.assertRaises(ValueError):
            jailbreak.validate_boot_args("a" * 300)

    def test_ipa_validation(self):
        with tempfile.TemporaryDirectory() as d:
            p = Path(d) / "Cydia.ipa"
            with zipfile.ZipFile(p, "w") as z:
                z.writestr("Payload/Cydia.app/Info.plist", b"plist")
                z.writestr("Payload/Cydia.app/Cydia", b"binary")
            info = jailbreak.validate_ipa(p)
            self.assertEqual(info["bundle"], "Cydia.app")


class QemuTests(unittest.TestCase):
    def test_command(self):
        with tempfile.TemporaryDirectory() as d:
            bundle = qemu.DeviceBundle(Path(d), "n88")
            (Path(d) / "kboot.bin").write_bytes(b"x")
            (Path(d) / "nand").mkdir()
            (Path(d) / "nor.bin").write_bytes(b"y")
            e = catalog.by_id("n88ap-10B141")
            plan = jailbreak.make_plan(e)
            cfg = qemu.QemuConfig(
                qemu=Path("qemu-system-arm"),
                device=bundle,
                plan=plan,
                display="vnc",
                vnc=":1",
            )
            cmd = cfg.command()
            self.assertEqual(cmd[0], "qemu-system-arm")
            self.assertIn("-M", cmd)
            self.assertIn("n88,kboot=", cmd[2])
            self.assertIn("boot-args=amfi_allow_any_signature=1", " ".join(cmd))
            self.assertIn("-vnc", cmd)


if __name__ == "__main__":
    unittest.main()
