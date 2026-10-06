# XSBOOT iBSS Patcher

The XSBOOT iBSS Patcher produces a patched raw iBSS for the iPhone XS
(`iPhone11,2`, board `D321AP`). Its supported profile prepares the Recovery
`go` handoff to a compatible XSBOOT payload.

The patcher is an offline image transformation tool. It does not install Linux,
exploit or unlock a device, sign or personalize firmware, or flash or boot the
result. Use it only with devices and software you own or are authorized to test.

## Before you start

You need:

- Python 3 and AArch64 GNU binutils. Debian/Ubuntu users can install these with
  `sudo apt install python3 binutils-aarch64-linux-gnu`.
- This project downloaded and unpacked on your computer.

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
output/ibss-patched.raw
```

The expected output is 2,271,600 bytes with SHA-256
`4deaab26918c0a6cec874e24a63651b1eeb7810d9ec2db5d41615fa765d9c098`.
The patcher reports the input and output hashes. The expected output identity
is documented in [What this patch supports](docs/patch-contract.md); do not use
an output that fails this check.

## TODOs
- Compatability with other devices (not only iPhone XS)

## Compatibility and limitations

The output is one component of a boot chain and requires a compatible XSBOOT
payload. It is not an IPSW, signed restore image, or standalone boot image. This
repository does not currently provide the other boot-chain components or a
device flashing procedure. Compatibility is limited to the exact input/profile
described here; support for other iBSS versions is tracked in [`TODO.md`](TODO.md).

For implementation, test, and contribution details, see
[`DEVELOPMENT.md`](DEVELOPMENT.md).

## Additional information

- [Supported input and output](docs/patch-contract.md)
- [How the patcher works](docs/how-it-works.md)
- [Legal information, including open-source distribution context](docs/legal.md)
- [License: GPL-3.0-or-later](LICENSE)
