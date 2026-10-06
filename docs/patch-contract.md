# Supported input and output

This patch profile supports one raw iBSS from an iPhone XS (`iPhone11,2`, board
`D321AP`). It prepares the Recovery `go` handoff to a compatible XSBOOT payload.

## Supported files

| File | Required size | Required SHA-256 |
|---|---:|---|
| Input `ibss.raw` | 2,271,600 bytes | `46cf9f14dbe7047cea1b40dc09e876cc3464857be9e0ad0d3f0f018218c93ec9` |
| Output `ibss-patched.raw` | 2,271,600 bytes | `4deaab26918c0a6cec874e24a63651b1eeb7810d9ec2db5d41615fa765d9c098` |

The Linux download command is in the root [`README.md`](../README.md). An iBSS
from another iOS release or device is not supported, even if its filename
contains `D321AP`.

## What the output is—and is not

The output is a raw, patched iBSS image—not an IPSW, signed update, complete
boot image, or Linux installation. The patcher does not sign, personalize,
flash, or boot the image. Starting Linux requires a compatible XSBOOT build and
additional boot artifacts; this repository does not provide those components.

The supported input/output pair was tested with a specific XSBOOT payload. This
does not establish compatibility with other iBSS or XSBOOT versions. Technical
patch details and offline test instructions are in
[`../DEVELOPMENT.md`](../DEVELOPMENT.md).
