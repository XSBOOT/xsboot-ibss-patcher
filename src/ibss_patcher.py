#!/usr/bin/env python3
"""Build the supported screen-enabled T8020/D321AP iBSS handoff image.

The image is always rebuilt from the canonical real iBSS.  The display patch
replaces the Summit display shutdown routine at raw 0x88358 with ``return 0``.
That routine sends DCS display-off/sleep commands, disables backend stages,
and calls mipi_dsim_quiesce(); no new MMIO or DSI writes are introduced.

The supported profile redirects only mode 0's switch entry to a verified code
cave. The trampoline retains FUN_00042320 and the mode's state/return setup,
while skipping the shared FUN_0003f5f0 call. Other modes keep their original
switch entries and cleanup call. The helper also performs event-token
transitions, so this is a targeted lifetime change, not a display-only patch.
It does not skip FUN_0003f710's later D0/D3 events. A bounded framebuffer
metadata hook snapshots the display handoff before SVC-7.
"""
from __future__ import annotations

import argparse
import hashlib
import os
from pathlib import Path
import shutil
import struct
import subprocess
import tempfile

ROOT = Path(__file__).resolve().parents[1]
INPUT_DIR = ROOT / "input"
INPUT_NAME = "ibss.raw"
DEFAULT_OUTPUT = ROOT / "output/ibss-patched.raw"

IMAGE_SIZE = 0x22A970
IMAGE_SHA256 = "46cf9f14dbe7047cea1b40dc09e876cc3464857be9e0ad0d3f0f018218c93ec9"
OUTPUT_SHA256 = "4deaab26918c0a6cec874e24a63651b1eeb7810d9ec2db5d41615fa765d9c098"

# (offset, expected word, replacement word)
PATCHES = {
    0x3164: (0x34000500, 0x14000028),  # cbz w0,0x3204 -> b 0x3204
    0x3220: (0xAA1303E2, 0xAA1603E2),  # mov x2,x19 -> mov x2,x22
    # pacibsp; sub sp,#0x30 -> mov w0,#0; ret
    0x88358: (0xD503237F, 0x52800000),
    0x8835C: (0xD100C3FF, 0xD65F03C0),
}

# Switch dispatch uses signed offsets from 0x3fd44. Entry 0 originally lands
# at 0x3fd90 (FUN_00042320; then shared FUN_0003f5f0). Mode 0 alone is redirected
# to this five-word trampoline; other table entries and the shared code remain.
DISPATCH_BASE = 0x3FD44
SWITCH_TABLE = 0x3FF44
MODE0_TABLE_ENTRY = SWITCH_TABLE
MODE0_TABLE_EXPECTED = 0x0000004C
CLEANUP_CALL = 0x3FD94
CLEANUP_CALL_WORD = 0x97FFFE17  # BL 0x3f5f0
OTHER_MODE_TABLE_ENTRY = SWITCH_TABLE + 11 * 4  # mode 11 still targets 0x3fd90
OTHER_MODE_TABLE_EXPECTED = 0x0000004C
CAVE = 0xC61A8
CAVE_WORDS = 5
CAVE_EXPECTED = bytes(CAVE_WORDS * 4)
SVC7_CALL = 0x5F60C
SVC7_EXPECTED = 0xD40000E1
SNAPSHOT_CAVE = CAVE + CAVE_WORDS * 4
SNAPSHOT_CAVE_END = 0xC63A8
SNAPSHOT_CAVE_CAPACITY = SNAPSHOT_CAVE_END - SNAPSHOT_CAVE
SNAPSHOT_STUB = Path(__file__).resolve().with_name("display_snapshot_stub.S")
SNAPSHOT_STUB_ADDRESS = SNAPSHOT_CAVE
LOWER_EL_SYNC_VECTOR = 0xC6C00
LOWER_EL_SYNC_VECTOR_WORD = 0xA90007E0  # STP x0,x1,[sp]
PRESERVED_PRECALL = 0x3FD90
PRESERVED_PRECALL_WORD = 0x94000964  # BL 0x42320
MODE_CONTINUATION = 0x3FDA0


def _branch(from_offset: int, to_offset: int, *, link: bool = False) -> int:
    delta = to_offset - from_offset
    if delta & 3 or not -(1 << 27) <= delta < (1 << 27):
        raise ValueError("AArch64 branch target is unaligned or out of range")
    opcode = 0x94000000 if link else 0x14000000
    return opcode | ((delta >> 2) & 0x03FFFFFF)


def assemble_snapshot_artifact() -> tuple[bytes, int]:
    assembler = shutil.which("aarch64-linux-gnu-as")
    linker = shutil.which("aarch64-linux-gnu-ld")
    objcopy = shutil.which("aarch64-linux-gnu-objcopy")
    nm = shutil.which("aarch64-linux-gnu-nm")
    if not assembler or not linker or not objcopy or not nm:
        raise RuntimeError("capture hook build requires the AArch64 GNU binutils")

    with tempfile.TemporaryDirectory(prefix="iphonexs-fb-snapshot-") as temp:
        directory = Path(temp)
        object_file = directory / "snapshot.o"
        elf_file = directory / "snapshot.elf"
        raw_file = directory / "snapshot.bin"
        subprocess.run([assembler, "-o", str(object_file), str(SNAPSHOT_STUB)],
                       check=True)
        subprocess.run([linker, "-e", "ibss_display_snapshot_stub",
                        f"--defsym=ibss_lower_el_sync_vector_continue=0x{LOWER_EL_SYNC_VECTOR + 4:x}",
                        f"-Ttext=0x{SNAPSHOT_STUB_ADDRESS:x}", "-o",
                        str(elf_file), str(object_file)], check=True)
        symbols = subprocess.run([nm, "-n", str(elf_file)], check=True,
                                 capture_output=True, text=True).stdout
        handler_address = None
        for line in symbols.splitlines():
            fields = line.split()
            if len(fields) == 3 and fields[2] == "ibss_display_abort_handler":
                handler_address = int(fields[0], 16)
                break
        if handler_address is None or handler_address < SNAPSHOT_STUB_ADDRESS:
            raise ValueError("abort handler symbol missing from capture hook")
        subprocess.run([objcopy, "-O", "binary", "-j", ".text",
                        str(elf_file), str(raw_file)], check=True)
        stub = raw_file.read_bytes()

    if not stub or len(stub) > SNAPSHOT_CAVE_CAPACITY:
        raise ValueError(
            f"snapshot hook size {len(stub)} exceeds cave capacity "
            f"{SNAPSHOT_CAVE_CAPACITY}")
    handler_offset = handler_address - SNAPSHOT_STUB_ADDRESS
    if handler_offset >= len(stub):
        raise ValueError("abort handler lies outside assembled hook blob")
    return stub, handler_offset


def assemble_snapshot_stub() -> bytes:
    return assemble_snapshot_artifact()[0]


def load_supported_input(input_dir: Path = INPUT_DIR) -> tuple[bytes, Path]:
    """Require exactly one supported Apple iBSS file in the input directory."""
    if not input_dir.is_dir():
        raise ValueError(f"input directory does not exist: {input_dir}")

    entries = [entry for entry in input_dir.iterdir()
               if entry.name != "README.md"]
    if len(entries) != 1:
        raise ValueError(
            f"expected exactly one iBSS file in {input_dir}; found {len(entries)}"
        )

    path = entries[0]
    if path.name != INPUT_NAME or path.is_symlink() or not path.is_file():
        raise ValueError(
            f"input must be a regular file named {INPUT_NAME!r}; found {path.name!r}"
        )

    source = path.read_bytes()
    digest = hashlib.sha256(source).hexdigest()
    if len(source) != IMAGE_SIZE or digest != IMAGE_SHA256:
        raise ValueError(
            "unsupported iBSS: expected canonical T8020/D321AP raw image "
            f"size={IMAGE_SIZE:#x} sha256={IMAGE_SHA256}; "
            f"got size={len(source):#x} sha256={digest}"
        )
    return source, path


def build_image(source: bytes, *, skip_mode0_cleanup_helper: bool = False,
                capture_framebuffer: bool = False) -> bytes:
    if capture_framebuffer and not skip_mode0_cleanup_helper:
        raise ValueError(
            "--capture-framebuffer requires --skip-mode0-cleanup-helper")

    digest = hashlib.sha256(source).hexdigest()
    if len(source) != IMAGE_SIZE or digest != IMAGE_SHA256:
        raise ValueError(
            f"unexpected canonical real D321AP iBSS identity: "
            f"size={len(source):#x} sha256={digest}"
        )

    image = bytearray(source)
    for off, (expect, replacement) in PATCHES.items():
        actual = struct.unpack_from("<I", image, off)[0]
        if actual != expect:
            raise ValueError(
                f"word at {off:#x}: {actual:#010x}, expected {expect:#010x}"
            )
        struct.pack_into("<I", image, off, replacement)

    if skip_mode0_cleanup_helper:
        for off, expected, label in (
            (MODE0_TABLE_ENTRY, MODE0_TABLE_EXPECTED, "mode-0 switch entry"),
            (OTHER_MODE_TABLE_ENTRY, OTHER_MODE_TABLE_EXPECTED,
             "mode-11 switch control"),
            (CLEANUP_CALL, CLEANUP_CALL_WORD, "shared cleanup call"),
            (PRESERVED_PRECALL, PRESERVED_PRECALL_WORD, "preserved pre-call"),
        ):
            actual = struct.unpack_from("<I", image, off)[0]
            if actual != expected:
                raise ValueError(
                    f"{label} at {off:#x}: {actual:#010x}, "
                    f"expected {expected:#010x}"
                )
        if image[CAVE:CAVE + len(CAVE_EXPECTED)] != CAVE_EXPECTED:
            raise ValueError("mode-0 cleanup trampoline cave is not zero-filled")

        cave_words = (
            _branch(CAVE, 0x42320, link=True),
            0x52800014,  # MOV W20,#0 (preserve original 0x3fd98)
            0x52800015,  # MOV W21,#0 (preserve original 0x3fd9c)
            0x52800000,  # FUN_0003f5f0 returns zero
            _branch(CAVE + 16, MODE_CONTINUATION),
        )
        struct.pack_into(f"<{CAVE_WORDS}I", image, CAVE, *cave_words)
        struct.pack_into("<I", image, MODE0_TABLE_ENTRY, CAVE - DISPATCH_BASE)

        if capture_framebuffer:
            actual_svc = struct.unpack_from("<I", image, SVC7_CALL)[0]
            if actual_svc != SVC7_EXPECTED:
                raise ValueError(
                    f"SVC-7 call at {SVC7_CALL:#x}: {actual_svc:#010x}, "
                    f"expected {SVC7_EXPECTED:#010x}")
            if image[SNAPSHOT_CAVE:SNAPSHOT_CAVE_END] != bytes(
                    SNAPSHOT_CAVE_CAPACITY):
                raise ValueError("framebuffer snapshot cave is not zero-filled")
            actual_vector = struct.unpack_from(
                "<I", image, LOWER_EL_SYNC_VECTOR)[0]
            if actual_vector != LOWER_EL_SYNC_VECTOR_WORD:
                raise ValueError(
                    f"lower-EL sync vector at {LOWER_EL_SYNC_VECTOR:#x}: "
                    f"{actual_vector:#010x}, expected "
                    f"{LOWER_EL_SYNC_VECTOR_WORD:#010x}")
            stub, handler_offset = assemble_snapshot_artifact()
            struct.pack_into("<I", image, SVC7_CALL,
                             _branch(SVC7_CALL, SNAPSHOT_STUB_ADDRESS))
            image[SNAPSHOT_CAVE:SNAPSHOT_CAVE + len(stub)] = stub
            struct.pack_into(
                "<I", image, LOWER_EL_SYNC_VECTOR,
                _branch(LOWER_EL_SYNC_VECTOR,
                        SNAPSHOT_STUB_ADDRESS + handler_offset))

    return bytes(image)


def changed_ranges(before: bytes, after: bytes) -> list[tuple[int, int]]:
    """Return changed byte ranges as half-open [start, end) offsets."""
    if len(before) != len(after):
        raise ValueError("cannot compare images of different lengths")
    ranges: list[tuple[int, int]] = []
    start: int | None = None
    for offset, (old, new) in enumerate(zip(before, after)):
        if old != new and start is None:
            start = offset
        elif old == new and start is not None:
            ranges.append((start, offset))
            start = None
    if start is not None:
        ranges.append((start, len(before)))
    return ranges


def ensure_output_is_not_input(input_path: Path, output_path: Path) -> None:
    """Reject output aliases of the source, including symlinks and hardlinks."""
    try:
        if output_path.resolve() == input_path.resolve():
            raise ValueError("refusing to overwrite source iBSS with patched output")
        if output_path.exists() and os.path.samefile(input_path, output_path):
            raise ValueError("refusing to overwrite source iBSS with patched output")
    except (OSError, RuntimeError) as error:
        raise ValueError(f"cannot safely resolve output path {output_path}") from error


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--input-dir", type=Path, default=INPUT_DIR,
                    help="directory containing exactly one supported ibss.raw")
    ap.add_argument("--output", type=Path)
    ap.add_argument("--check-only", action="store_true")
    args = ap.parse_args()

    source, input_path = load_supported_input(args.input_dir)
    output = args.output or DEFAULT_OUTPUT
    ensure_output_is_not_input(input_path, output)
    # The public CLI emits the one device-validated profile. Alternate modes
    # remain available only to the testable build_image() API, not as release
    # command-line options.
    image = build_image(source, skip_mode0_cleanup_helper=True,
                        capture_framebuffer=True)
    output_digest = hashlib.sha256(image).hexdigest()
    if output_digest != OUTPUT_SHA256:
        raise ValueError(
            f"unexpected output for supported profile: sha256={output_digest}; "
            f"expected {OUTPUT_SHA256}"
        )
    print("patches:", {
        hex(k): f"{v[0]:#010x}->{v[1]:#010x}" for k, v in PATCHES.items()
    })
    print(f"profile=screen-enabled-pre-svc7-framebuffer-handoff-v1")
    print(f"mode0_switch: {MODE0_TABLE_ENTRY:#x} "
          f"{MODE0_TABLE_EXPECTED:#010x}->{CAVE - DISPATCH_BASE:#010x}")
    print(f"mode0_cleanup_cave={CAVE:#x} words=" + ",".join(
        f"{word:#010x}" for word in struct.unpack_from(
            f"<{CAVE_WORDS}I", image, CAVE)))
    branch = struct.unpack_from("<I", image, SVC7_CALL)[0]
    vector_branch = struct.unpack_from(
        "<I", image, LOWER_EL_SYNC_VECTOR)[0]
    print(f"framebuffer_snapshot_hook={SNAPSHOT_STUB_ADDRESS:#x} "
          f"bytes={len(assemble_snapshot_stub())} "
          f"svc7_branch={branch:#010x}")
    print(f"lower_el_abort_vector={LOWER_EL_SYNC_VECTOR:#x} "
          f"handler_branch={vector_branch:#010x}")
    print(f"input={input_path.name} size={len(source)} "
          f"sha256={hashlib.sha256(source).hexdigest()}")
    print(f"output={output.name} size={len(image)} sha256={output_digest}")
    print("changed_ranges=" + ",".join(
        f"[{start:#x},{end:#x})" for start, end in changed_ranges(source, image)))
    if args.check_only:
        return
    output.parent.mkdir(parents=True, exist_ok=True)
    output.write_bytes(image)
    print(f"wrote {output}")


if __name__ == "__main__":
    raise SystemExit(main())
