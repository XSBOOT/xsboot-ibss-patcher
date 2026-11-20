# XSBOOT iBSS Patcher

The XSBOOT iBSS Patcher produces the default screen-enabled, quiesce-skip raw
iBSS for iPhone XS (`iPhone11,2`, board `D321AP`). Its profile prepares the
Recovery `go` handoff to XSBOOT while skipping `platform_quiesce_hardware`.

The patcher is an offline image transformation tool. It does not install Linux,
exploit or unlock a device, sign or personalize firmware, or flash or boot the
result. Use it only with devices and software you own or are authorized to test.

## Before you start

You need:

- Python 3 and AArch64 GNU binutils. Debian/Ubuntu users can install these with
  `sudo apt install python3 binutils-aarch64-linux-gnu`.
- A local copy of this repository.

## Download the supported input (Linux)

Run this from the repository root:

```sh
curl -fL --output input/ibss.raw \
  'https://raw.githubusercontent.com/tuanemss/usbliter8-diag/28859d5e6ed7e49e5a63765a1a7ebaad219fbe06/resources/bootchain/t8020/D321AP/ibss.raw'
```

The download must be 2,271,600 bytes with SHA-256
`46cf9f14dbe7047cea1b40dc09e876cc3464857be9e0ad0d3f0f018218c93ec9`.
The patcher repeats this validation before modifying the image and rejects any
other build.

## Make the patched file

Open a terminal in this project's folder. After placing the verified input at
`input/ibss.raw`, run:

```sh
python3 src/ibss_patcher.py
```

On success, the patched raw image is written to:

```text
output/ibss-linux-quiesce-skip.raw
```

The output is 2,271,600 bytes. The patcher checks each original instruction
before replacement, prints the incoming iBSS identity and changed ranges, and
does not require a generated-output hash. The default profile includes the
screen-preservation and framebuffer metadata handoff, and NOPs the call to
`platform_quiesce_hardware` at raw offset `0x5f59c`.

## Compatibility and limitations

Skipping quiesce leaves iBSS-managed hardware state active across the handoff;
it is a device-specific experimental profile. The output is one component of a
boot chain and requires a compatible XSBOOT payload. It is not an IPSW, signed
restore image, or standalone boot image. This repository does not currently
provide the other boot-chain components or a device flashing procedure.
Compatibility is limited to the exact input and profile described here. Other
iBSS versions and other devices are not supported; the open limitations are
tracked in [`TODO.md`](TODO.md).

For implementation, test, and contribution details, see
[`DEVELOPMENT.md`](DEVELOPMENT.md).

## Additional information

- [Supported input and output](docs/patch-contract.md)
- [How the patcher works](docs/how-it-works.md)
- [Legal information, including open-source distribution context](docs/legal.md)
- [License: GPL-3.0-or-later](LICENSE)
