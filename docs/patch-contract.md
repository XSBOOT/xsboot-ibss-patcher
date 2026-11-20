# Supported input and output

The default patch profile supports one raw iBSS from iPhone XS (`iPhone11,2`,
board `D321AP`). It prepares the screen-enabled Recovery `go` handoff to XSBOOT
and skips the `platform_quiesce_hardware` call.

## Supported files

| File | Required size | Identity check |
|---|---:|---|
| Input `ibss.raw` | 2,271,600 bytes | SHA-256 `46cf9f14dbe7047cea1b40dc09e876cc3464857be9e0ad0d3f0f018218c93ec9` |
| Output `ibss-linux-quiesce-skip.raw` | 2,271,600 bytes | No output hash gate; each patch site and code cave is validated |

The Linux download command is in the root [`README.md`](../README.md). An iBSS
from another iOS release or device is not supported, even if its filename
contains `D321AP`.

## What the output is—and is not

The default profile NOPs the call at raw offset `0x5f59c` to
`platform_quiesce_hardware`, preserving the existing hardware state across the
handoff. It also retains the existing screen-preservation and framebuffer
metadata patches. This does not add a NAND preload producer.

The output is a raw, patched iBSS image—not an IPSW, signed update, complete
boot image, or Linux installation. The patcher does not sign, personalize,
flash, or boot the image. Starting Linux requires a compatible XSBOOT build and
additional boot artifacts; this repository does not provide those components.

The quiesce-skip profile reached Linux userspace markers in the recorded
2026-10-12 experiment, but NAND Identify timed out. A successful build is not a
claim of compatibility with every XSBOOT/Linux combination. Technical patch
details and offline test instructions are in
[`../DEVELOPMENT.md`](../DEVELOPMENT.md).
