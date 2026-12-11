# Architecture

## Why qemu-ios, not hackiOS

`r/hackios` and the repos it spawned port the XNU kernel to run **natively**
on specific Android phones (Snapdragon 8 Elite, Exynos 990, Tensor G3). That
needs an unlocked bootloader, device-specific drivers and a modern iOS build;
there is no path from it to iOS 6 on a generic PC or phone.

`qemu-ios` emulates the actual Apple SoCs (S5L8900/8720/8920 and A4) well
enough to boot Apple's firmware: boot chain, NOR/NAND, framebuffer, touch,
audio, Wi-Fi, usbmux/AFC. Its `-M n88` (iPhone 3GS), `-M iPhone-4`,
`-M iPod-Touch-4G` and `ipad1` machines cover the iOS 6 generation. The
upstream firmware catalogue marks those iOS 6 builds `experimental` and lists
the ones that reach a home screen — e.g. `n88ap-10B141` (6.1),
`n88ap-10B146` (6.1.2), `n81ap-10B144` (6.1), `n90ap-10B144` (6.1).

## Layers

1. **Firmware catalogue** (`ios6box/catalog_data.py`)
   A public subset of Light Touch's catalogue: SHA‑1, byte size, AES keys and
   the machine recipe for five iOS 6 builds. Used to identify a user's IPSW
   and to decrypt its components.

2. **Firmware tools** (`ios6box/aes.py`, `ipsw.py`)
   Dependency‑free AES‑128‑CBC (with an optional `cryptography` backend), IMG3
   tag parser/decryptor and Apple `complzss`/LZSS decompressor. This turns an
   IPSW component into a Mach‑O kernelcache (`decrypt kernelcache`).

3. **Device bundle** (`ios6box/device.py`)
   qemu-ios does not boot an IPSW directly. It boots a prepared directory:
   `kboot.bin`, `nand/`, `nor.bin` (+ identity/lock files). On macOS the real
   `firmwarekit create` builds it. On Windows/Android this project imports a
   bundle prepared elsewhere.

4. **Jailbreak plan** (`ios6box/jailbreak.py`)
   Boot arguments plus AppSync/Cydia settings, serialised to
   `devices/<id>/jailbreak.json`. The activation button and `run` read it.

5. **Launcher** (`ios6box/qemu.py`, `gui.py`, `cli.py`)
   Builds the QEMU command line, starts/stops the process and exposes the
   one‑button appliance UI. Android uses the same pieces through shell
   scripts and a VNC display.

## Boot command (iPhone 3GS example)

```
qemu-system-arm \
  -M n88,kboot=devices/n88ap-10B141/kboot.bin,nand=devices/n88ap-10B141/nand,\
nor-rw=devices/n88ap-10B141/nor.bin,\
boot-args=amfi_allow_any_signature=1\ cs_enforcement_disable=1 \
  -cpu max -m 1536M -display sdl -serial file:logs/n88ap-10B141-serial.log
```

For Android the last part becomes `-display none -vnc 127.0.0.1:5900`.

## Data flow

```
IPSW ──identify(SHA1)──> entry ──firmwarekit──> device bundle
                                                     │
                                    jailbreak.json ───┤
                                                     ▼
                                              qemu-system-arm ──> screen
```

Nothing is downloaded or executed from the network at runtime. The only
network path is an explicit, user‑initiated firmware download or the emulated
device's own Wi‑Fi.

## Known gaps

- FirmwareKit has no supported Windows build; the bundle must be prepared on
  macOS (or obtained from a source you trust).
- Cydia is installed with `ideviceinstaller` through the emulated USB bridge;
  the IPA itself is user‑supplied.
- Upstream statuses for iOS 6 are `experimental`: builds boot and pass checks,
  but they have not had the same amount of use as the stable 3.1.3 image.
