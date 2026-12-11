# Preparing the device bundle (the one unavoidable manual step)

`qemu-ios` does not boot an IPSW directly. It boots a **prepared device**:
a directory with `kboot.bin`, `nand/`, `nor.bin` and identity files. The tool
that builds it, `firmwarekit`, is a Swift program from Light Touch. Its CLI
target is `FirmwareKitCLI`; there is no official Windows binary.

## On macOS (supported)

1. Clone Light Touch and build the CLI:

   ```sh
   git clone --depth 1 https://github.com/samhenrigold/LightTouchMac.git
   cd LightTouchMac/Packages/FirmwareKit
   swift build -c release --product FirmwareKitCLI
   ```

2. Fetch the full catalogue and prepare the device:

   ```sh
   cd /path/to/iOS6Box
   py -3 tools/fetch_catalog.py
   FW=~/LightTouchMac/Packages/FirmwareKit/.build/release/firmwarekit
   "$FW" create \
     --catalog tools/firmware-catalog.json \
     --id n88ap-10B141 \
     --ipsw firmware/iPhone2,1_6.1_10B141_Restore.ipsw \
     --out devices/n88ap-10B141
   ```

3. Copy the whole `devices/n88ap-10B141/` folder to the Windows machine and
   import it with the **«Импорт образа»** button (or
   `py -3 -m ios6box prepare <ipsw> --import-bundle <folder>`).

## On Windows (experimental, not automated)

The community port `namde-v/lighttouch-cross` adapts FirmwareKit to Windows
with Swift 6.4.1. If you already have Swift for Windows:

```bat
git clone --depth 1 https://github.com/namde-v/lighttouch-cross.git
cd lighttouch-cross\Packages\FirmwareKit
swift build -c release --product FirmwareKitCLI
```

Then run the same `create` command as above with the produced `.exe`. This
route is work-in-progress upstream and is not part of the automated setup.

## Why this cannot be skipped

The preparation decrypts the whole boot chain, builds the KBoot image, lays
out the HFS+ system/data partitions inside NAND, synthesises NOR, keybags and
lockdown identity records, and installs the guest tools/AppSync. That work is
 FirmwareKit's ~30k lines of Swift; it is not duplicated in this project.
