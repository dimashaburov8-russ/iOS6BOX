# Device bundles

qemu-ios boots a *prepared device*, not a raw IPSW. A bundle directory is
named after the catalogue id and contains at least:

```
devices/n88ap-10B141/
    kboot.bin
    nor.bin
    nand/
    jailbreak.json       # written by `ios6box jailbreak`
    identity.json        # FirmwareKit output (mode 600)
    device.lock.json
```

First fetch the upstream catalogue (needed by FirmwareKit itself):

```
py -3 -m ios6box fetch-catalog
```

Create one on macOS with:

```
firmwarekit create --catalog tools/firmware-catalog.json \
  --id n88ap-10B141 \
  --ipsw firmware/iPhone2,1_6.1_10B141_Restore.ipsw \
  --out devices/n88ap-10B141
```

Or import a bundle you already have:

```
py -3 -m ios6box prepare <ipsw> --import-bundle <path-to-bundle>
```

Every device get its own copy of `nor.bin`/NAND: QEMU writes to them. Bundles
are user data and are ignored by git.
