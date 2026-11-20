# How the patcher works

This document describes the default patch profile at a high level. It is
not a procedure for booting, flashing, signing, or exploiting a device. The
patcher operates only on a local, operator-supplied raw iBSS file and writes a
separate local output file.

## Overview

```text
supported raw iBSS
        |
         | canonical incoming identity and patch-site checks
        v
checked in-place changes + assembled hook
        |
         | range and cave validation
        v
patched raw iBSS
```

The public command always builds the same screen-enabled, quiesce-skip,
pre-SVC-7 framebuffer handoff profile. It is specific to the iPhone XS (`iPhone11,2`) board `D321AP`
input identified in [Supported input and output](patch-contract.md). It is not a
general iBSS patcher and does not accept other iBSS versions.

## 1. Strict input validation

The patcher expects exactly one regular file named `ibss.raw` in `input/`
(apart from `README.md`). Before changing anything, it verifies:

- the input is not a symlink;
- the size is `0x22a970` bytes (2,271,600 bytes);
- the SHA-256 digest is
  `46cf9f14dbe7047cea1b40dc09e876cc3464857be9e0ad0d3f0f018218c93ec9`.

It rejects a missing input, additional input files, an incorrect filename, or a
file with a different identity. The pinned Linux download command is in the
root [README](../README.md).

## 2. Checked fixed-word patches

The patcher copies the validated input into memory. Every fixed-word change is
made only after the original AArch64 instruction matches the expected word.
This prevents the offsets from silently being applied to a different build.

The supported profile makes these fixed changes:

| Raw offset | Change | Role in this profile |
|---|---|---|
| `0x3164` | `cbz` to unconditional branch | Changes the image-verifier branch. |
| `0x3220` | `mov x2,x19` to `mov x2,x22` | Selects the handoff target register. |
| `0x5f59c` | `bl platform_quiesce_hardware` to NOP | Keeps iBSS-managed hardware active across `go`. |
| `0x88358..0x88360` | routine entry to `mov w0,#0; ret` | Avoids the identified display-shutdown routine. |

These descriptions identify the behavior relevant to the profile; they do not
make the output a signed firmware image or bypass the need for any separate
authorization needed to use it.

## 3. Mode-0 cleanup trampoline

The profile verifies the original mode-0 switch-table entry, a control entry for
mode 11, the shared cleanup call, and a pre-call instruction. It also requires a
20-byte zero-filled code cave at raw offset `0xc61a8`.

Only mode 0's switch entry (`0x3ff44`) is changed. It is redirected to a
five-instruction trampoline in that cave. The trampoline:

1. retains the original call to `FUN_00042320`;
2. retains the mode's original `w20` and `w21` state setup;
3. supplies a zero return value in place of the shared cleanup-helper result;
4. branches to the original continuation at `0x3fda0`.

The shared helper call itself and the entries for other modes are left in place.
This is intentionally narrower than removing the helper globally.

## 4. Framebuffer metadata hook

The public profile assembles `src/display_snapshot_stub.S` with the AArch64 GNU
assembler, linker, `objcopy`, and `nm`. The patcher rejects the build if those
tools are unavailable, the assembled hook does not fit, or the abort-handler
symbol is outside the hook.

The assembled hook is copied into a separately checked zero-filled cave beginning
at `0xc61bc`. The original `SVC #7` instruction at `0x5f60c` is replaced by a
branch to the hook. The hook:

- runs only for the expected Recovery `go` SVC route;
- validates the XSBOOT mailbox header and record size;
- clears the mailbox state before collecting data;
- reads a bounded set of display descriptor and memory-region metadata;
- publishes the record only after validation succeeds; and
- forwards the original SVC arguments unchanged to the original `SVC #7` path.

The hook is metadata-only: it does not copy framebuffer pixels.

The patcher also redirects the lower-EL synchronous exception-vector instruction
at `0xc6c00` to a small handler in the hook. That handler recognizes a lower-EL
data abort only while the capture portion is executing, resumes the original SVC
path for that case, and otherwise forwards execution to the original vector
continuation. This makes a failed metadata read leave the mailbox unpublished
rather than turning it into a captured record.

## 5. Output validation and write safety

There is no generated-output hash gate. The builder checks expected original
instruction words, zero-filled caves, assembled-hook bounds, and emits the exact
changed byte ranges. It prints the incoming identity and output size. In normal
mode it writes `output/ibss-linux-quiesce-skip.raw`; with `--check-only`, it performs all
validation and build checks without writing an output file.

An explicit `--output` path is allowed, but the tool rejects a path resolving to
the input file, including an existing symlink or hardlink alias. This prevents a
patched output from overwriting the canonical source image.

## Verification

Offline tests use a synthetic image, so this repository does not need to
redistribute Apple firmware. They verify input rejection, expected changes,
preservation of unaffected bytes, hook ABI behavior, and modeled abort paths.
Run them from the repository root:

```sh
python3 -m unittest discover -s tests -v
```

For the exact supported input and output identities, see
[Supported input and output](patch-contract.md). For usage and safety limits,
see the [README](../README.md) and [legal information](legal.md).
