# No Mac? Use a free macOS runner once

A Windows PC cannot finish one FirmwareKit step: it needs real loop devices and
an HFS+ mount to edit the system/data volumes. The rest (QEMU, IPSW,
decryption, jailbreak plan) is already done locally.

## What to do (about 5 minutes, no Mac)

1. Create a **free GitHub account** if you don't have one.
2. Create a new public repository and upload the contents of the **clean
   folder `iOS6Box-github`** (or the zip `iOS6Box-source.zip`), not the
   original `iOS6Box` folder — the latter holds your 800 MB IPSW and the
   compiled emulator. The clean folder has only 48 source files (~0.13 MB)
   and includes `.github/workflows/prepare-device.yml`.
3. Open the repo → **Actions** → **Prepare iOS 6 device (no Mac needed)** →
   **Run workflow**. Wait ~5–10 minutes.
4. Download the artifact `n88ap-10B141-jailbroken` from that run. On a public
   repo it is also available without logging in:

   ```
   https://nightly.link/<your-user>/<your-repo>/workflows/prepare-device/main/n88ap-10B141-jailbroken.zip
   ```

5. Unzip it into `iOS6Box/devices/n88ap-10B141/` on this PC (there should be
   `kboot.bin`, `nor.bin`, `nand/` inside).
6. Run `launchers/windows/Start-iOS6.bat` and press **«Активировать iOS»**.

The workflow downloads Apple's IPSW from a public archive, verifies its
published SHA-1, builds the guest tools from qemu-ios source and calls
`firmwarekit create --jailbreak --skip-setup`. Nothing Apple-proprietary is
stored in the workflow or uploaded as source.

If you prefer, you can run the same `firmwarekit create` command on any Mac —
see `docs/PREPARE-BUNDLE.md`.
