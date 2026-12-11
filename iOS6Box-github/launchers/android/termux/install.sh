#!/data/data/com.termux/files/usr/bin/bash
# iOS 6 Box — install/build the qemu-ios engine inside Termux. NO ROOT REQUIRED.
set -euo pipefail

BASE="$HOME/ios6box"
SRC="$BASE/src/qemu-ios"
BIN="$BASE/bin"
mkdir -p "$BIN" "$BASE/devices" "$BASE/firmware" "$BASE/logs"

echo "==> Installing Termux build dependencies"
pkg update -y
pkg install -y git python clang make meson ninja pkg-config \
  glib pixman openssl libslirp libpng jpeg zlib termux-api >/dev/null

if [ ! -d "$SRC/.git" ]; then
  echo "==> Fetching qemu-ios (GPL-2.0)"
  git clone --depth 1 https://github.com/samhenrigold/qemu-ios.git "$SRC"
fi

cd "$SRC"
mkdir -p build
cd build
if [ ! -f config-host.mak ]; then
  echo "==> Configuring"
  ../configure \
    --target-list=arm-softmmu \
    --disable-sdl --disable-gtk --disable-capstone --disable-fuse \
    --disable-docs \
    --extra-cflags="-I$PREFIX/include" \
    --extra-ldflags="-L$PREFIX/lib"
fi

echo "==> Building (this takes a while on a phone)"
make -j"$(nproc || echo 2)"

cp qemu-system-arm "$BIN/qemu-system-arm"
echo "==> Installed: $BIN/qemu-system-arm"
echo "Next: copy a prepared device bundle into $BASE/devices/<entry>/ (see ../../README.md)"
