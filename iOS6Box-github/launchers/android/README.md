# Android (no root)

There is no root-friendly way to boot a stock iOS kernel from a normal Android
app: a custom QEMU with the Apple machine models has to run somewhere. The
practical no-root solution is **Termux** — an ordinary APK — plus a VNC viewer
APK. All firmware and VM state stays in Termux's private directory.

## Install

1. Install Termux from F-Droid (the Play Store build is outdated).
2. Install a VNC viewer, e.g. *VNC Viewer* or *bVNC* from F-Droid.
3. In Termux:

```sh
pkg install termux-api git python
cd ~
git clone <this-repo> ios6box-app
cp ios6box-app/launchers/android/termux/install.sh ~/install-ios6.sh
chmod +x ~/install-ios6.sh
~/install-ios6.sh
```

The script builds `qemu-ios` from source inside Termux (`aarch64` host, TCG
emulating ARM). It does **not** need root and does not modify the system.

## Firmware / device bundle

qemu-ios boots a *prepared device* (`kboot.bin`, `nand/`, `nor.bin`), not a bare
IPSW. Prepare it once with `firmwarekit create` on macOS (see
[`docs/ARCHITECTURE.md`](../../docs/ARCHITECTURE.md)) and copy the resulting
directory to:

```
~/ios6box/devices/<catalog-id>/      # e.g. ~/ios6box/devices/n88ap-10B141/
```

Put `jailbreak.json` in the same directory (the Windows GUI writes it; on
Android you can copy it from the PC or create it manually — see
[`docs/JAILBREAK.md`](../../docs/JAILBREAK.md)).

## Boot

```sh
~/ios6box-app/launchers/android/termux/start.sh n88ap-10B141
```

Then open the VNC viewer and connect to `127.0.0.1:5900`.

Controls in QEMU's SDL/VNC view: `H` = Home, `P` = power, `=`/`-` = volume;
mouse drag = touch.

## Limits

- First boot takes minutes on a phone; expect ~10 FPS in the GUI.
- Only 64-bit Android devices are supported.
- The build needs several GB of free space.
- No Apple firmware, no Cydia payload and no prepared device are distributed
  here. You must supply your own.
