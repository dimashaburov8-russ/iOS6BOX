# Building qemu-ios on Windows x86-64

`qemu-system-arm.exe` with the Apple machine models is not published as a
Windows binary. build it with MSYS2/MinGW (or WSL2; the GUI can call the WSL
binary through `wsl.exe`).

## MSYS2

1. Install MSYS2 from <https://www.msys2.org/> and open **MSYS2 MINGW64**.
2. Install dependencies:

   ```sh
   pacman -Syu
   pacman -S git make mingw-w64-x86_64-toolchain mingw-w64-x86_64-glib2 \
     mingw-w64-x86_64-pixman mingw-w64-x86_64-openssl \
     mingw-w64-x86_64-SDL2 mingw-w64-x86_64-meson mingw-w64-x86_64-ninja \
     mingw-w64-x86_64-pkgconf python
   ```

3. Build the patched FFmpeg helper if you need H.264 passthrough (optional
   for a first boot) — see upstream `scripts/configure-patched-ffmpeg`.
4. Configure and build:

   ```sh
   git clone --depth 1 https://github.com/samhenrigold/qemu-ios.git
   cd qemu-ios
   mkdir build && cd build
   ../configure --target-list=arm-softmmu --enable-sdl \
     --disable-capstone --disable-fuse \
     --extra-cflags="-I/mingw64/include" \
     --extra-ldflags="-L/mingw64/lib -lcrypto"
   ninja
   ```

5. Copy `build/qemu-system-arm.exe` (plus the DLLs it needs) to
   `iOS6Box/tools/qemu/` on the Windows side.

   You can verify it with:

   ```bat
   tools\qemu\qemu-system-arm.exe -M help | findstr /i "n88 iPhone-4 iPod-Touch-4G"
   ```

6. Alternatively set `IOS6BOX_QEMU` to the binary path, or pass `--qemu`.

## Points to watch

- QEMU's build needs Python with `distlib`; install it with
  `python -m pip install distlib`.
- If SDL is unavailable, build headless (`--disable-sdl`) and use
  `-display none -vnc :0`; connect a Windows VNC viewer. `ios6box run <id>
  --display vnc` does this automatically.
- AES/SHA1 in the emulator need OpenSSL dev headers; without them `configure`
  succeeds but the boot chain fails.
- QEMU is GPL‑2.0. Keep the source and license notices with the binary.

## WSL2 variant

```sh
sudo apt install build-essential git ninja-build meson libglib2.0-dev \
  libpixman-1-dev libssl-dev libslirp-dev
git clone --depth 1 https://github.com/samhenrigold/qemu-ios.git
cd qemu-ios && mkdir build && cd build
../configure --target-list=arm-softmmu --disable-sdl
ninja
```

Then `set IOS6BOX_QEMU=wsl.exe` will not work directly; use a small wrapper
`.cmd` that calls `wsl.exe <path-to-qemu-system-arm> "$@"` and point
`IOS6BOX_QEMU` at the wrapper.
