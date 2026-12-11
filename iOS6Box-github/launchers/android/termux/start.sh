#!/data/data/com.termux/files/usr/bin/bash
# Boots a prepared iOS 6 device under QEMU with a VNC display.
# No root: everything lives in Termux's private storage.
set -euo pipefail

BASE="$HOME/ios6box"
ENTRY="${1:-n88ap-10B141}"
VNC="${VNC:-127.0.0.1:5900}"
MACHINE="${MACHINE:-n88}"
RAM="${RAM:-1536}"
DEV="$BASE/devices/$ENTRY"

QEMU="$BASE/bin/qemu-system-arm"
[ -x "$QEMU" ] || { echo "Run install.sh first" >&2; exit 1; }
[ -d "$DEV/nand" ] || { echo "Missing device bundle: $DEV" >&2; exit 1; }

BOOT_ARGS="$(ENTRY="$ENTRY" python3 -c 'import json,os,pathlib; p=pathlib.Path.home()/"ios6box"/"devices"/os.environ["ENTRY"]/"jailbreak.json"; print(json.loads(p.read_text())["boot_args"] if p.exists() else "amfi_allow_any_signature=1 cs_enforcement_disable=1")')"

case "$ENTRY" in
  n81ap-*) MACHINE="iPod-Touch-4G" ;;
  n90ap-*) MACHINE="iPhone-4" ;;
  n88ap-*) MACHINE="n88" ;;
esac

OPTS="kboot=$DEV/kboot.bin,nand=$DEV/nand,boot-args=$BOOT_ARGS"
if [ -f "$DEV/nor.bin" ]; then OPTS="$OPTS,nor-rw=$DEV/nor.bin"; fi

echo "Booting $ENTRY on -M $MACHINE"
echo "Open a VNC viewer (e.g. VNC Viewer from F-Droid) and connect to $VNC"

exec "$QEMU" \
  -M "$MACHINE,$OPTS" \
  -cpu max -m "${RAM}M" \
  -display none -vnc "$VNC" \
  -serial "file:$BASE/logs/$ENTRY-serial.log" \
  -qmp "unix:$BASE/logs/$ENTRY-qmp.sock,server,nowait"
