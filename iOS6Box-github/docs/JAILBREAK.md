# Jailbreak in iOS 6 Box

## What "jailbroken" means here

On the emulated A4/S5L89xx devices the kernel is handed its command line by
iBoot. qemu-ios exposes it as the machine property `boot-args`, so code
signing can be disabled without patching the kernelcache binary:

```
boot-args=amfi_allow_any_signature=1 cs_enforcement_disable=1
```

These are the arguments qemu-ios itself uses for its standard emulator
images; AMFI lets ad‑hoc signed binaries run through iOS 9. The alternative
older style, `amfi_get_out_of_my_way=1 cs_enforcement_disable=1`, is available
with `--legacy` but is not preferred on iOS 6.

Arguments are limited to 255 bytes (a `%` counts twice) because iBoot formats
them with `snprintf(..., 0x100, ...)`. `jailbreak.validate_boot_args` enforces
that.

Root filesystem access and AppSync are properties of the prepared device:
the FirmwareKit recipe for these builds sets `appsync: true`, so installd
accepts decrypted IPAs. Activation is bypassed by using a prepared device
whose lockdown records are synthetic (the standard qemu-ios flow); no call to
Apple's activation servers is made.

## Cydia

Cydia is **not** bundled. To install it:

1. Obtain a Cydia IPA for iOS 6/armv7 from a source you trust. The file must
   be a normal IPA with one `Payload/<Name>.app/Info.plist`.
2. Put it anywhere and register it:

   ```
   py -3 -m ios6box jailbreak n88ap-10B141 --cydia C:\path\Cydia.ipa
   ```

   This writes `devices/n88ap-10B141/jailbreak.json` and prints the install
   command.
3. Boot the device, then on the host run:

   ```
   ideviceinstaller -i "C:\path\Cydia.ipa"
   ```

   The emulated USB device is exposed through the qemu-ios usbmux bridge, so
   libimobiledevice tools talk to it like to a real phone. If you use the VNC
   setup on Android, run this on the machine that hosts the bridge or install
   the IPA before copying the bundle.

`ios6box.jailbreak.validate_ipa` checks the IPA structure before the plan is
written; it does not inspect or execute the app.

## Status / verification

```
py -3 -m ios6box status n88ap-10B141
```

reports whether the bundle and `jailbreak.json` exist. A running device can be
checked the normal way: open Cydia, or run a binary with an ad‑hoc signature.

## What is deliberately not done

- No kernelcache binary patch, no evasi0n/p0sixspwn payloads, no Cydia source
  code, no apt repositories: those belong to their own projects and would
  require redistributing third‑party code.
- No automatic download of a Cydia IPA: availability and trust vary, and the
  user must choose the source.
- No "untethered" persistence hack: changes live in the device bundle's NAND
  and persist across boots, which is the equivalent for an emulator.
