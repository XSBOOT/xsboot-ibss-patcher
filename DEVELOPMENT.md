# Development notes

This file is for contributors changing or validating the patcher. If you only
want to create a patched iBSS, use the [end-user guide](README.md).

## Run offline tests

From the repository root:

```sh
python3 -m unittest discover -s tests -v
```

The tests use test fixtures and do not need the private Apple iBSS input.

## Build requirements and output

The patcher needs Python 3 and these AArch64 GNU binutils executables on `PATH`:

```text
aarch64-linux-gnu-as
aarch64-linux-gnu-ld
aarch64-linux-gnu-objcopy
aarch64-linux-gnu-nm
```

The patcher writes `output/ibss-patched.raw`. The canonical input and generated
firmware-derived output are ignored by Git and must not be committed.

## Patch implementation contract

The only supported input is a 2,271,600-byte raw T8020/D321AP iBSS with SHA-256
`46cf9f14dbe7047cea1b40dc09e876cc3464857be9e0ad0d3f0f018218c93ec9`. The
expected output SHA-256 is
`4deaab26918c0a6cec874e24a63651b1eeb7810d9ec2db5d41615fa765d9c098`.

The profile modifies these raw-image ranges:

- `0x3164..0x3168`: image4 verifier branch (`0x34000500` → `0x14000028`).
- `0x3220..0x3224`: handoff target register (`0xaa1303e2` → `0xaa1603e2`).
- `0x3ff44..0x3ff48`: mode-0 switch entry to trampoline at `0xc61a8`.
- `0x88358..0x88360`: display shutdown routine replaced with `mov w0,#0; ret`.
- `0xc61a8..0xc61bc`: mode-0 trampoline in a verified zero-filled cave.
- `0xc61bc..0xc63a8` (assembled hook bytes): bounded pre-SVC-7 framebuffer
  metadata capture.
- `0xc6c00..0xc6c04`: lower-EL synchronous-vector detour to guarded abort handler.

The handoff is iBSS Recovery `go` to XSBOOT at `0x802000000`, selected by
`(x0=0x802000000, x1=0, x2=1)`. The hook records framebuffer metadata in the
XSBOOT mailbox at payload offset `0x10000` before forwarding the original SVC-7
arguments. DRAM is already initialized by iBSS; this profile is not a
cold-DRAM initializer and does not support the SRAM XSBOOT entry route.

The tested development pairing is patched iBSS SHA-256
`4deaab26918c0a6cec874e24a63651b1eeb7810d9ec2db5d41615fa765d9c098` and XSBOOT
SHA-256 `d3c61297d64b2387ce2785fa3390f94951d6059a1b47e0c2ca01013afe5a5238`.
No other hashes or versions are implied to be compatible.

## Internal/release checklist

See [`TODO_intern.md`](TODO_intern.md) for release, provenance, and validation
chores. Do not commit operator-supplied firmware or device-specific captures.
