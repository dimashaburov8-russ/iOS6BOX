# Cydia payload

This directory intentionally contains **no** Cydia code. It only describes
what a user-supplied, legitimate Cydia IPA has to look like
(`manifest.json`) and how it is installed.

Workflow:

1. Get a Cydia IPA for iOS 6/armv7 from a source you trust.
2. `py -3 -m ios6box jailbreak n88ap-10B141 --cydia <that.ipa>`
3. Boot, then `ideviceinstaller -i <that.ipa>` through the emulated USB bridge.

See [`docs/JAILBREAK.md`](../../docs/JAILBREAK.md) for the boot arguments and
the explanation of AppSync.
