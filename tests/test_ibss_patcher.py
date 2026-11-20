#!/usr/bin/env python3
"""Tests for the mode-0 iBSS cleanup-helper bypass candidate."""
from __future__ import annotations

import hashlib
import os
import struct
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
import ibss_patcher as candidate

try:
    from unicorn import UC_ARCH_ARM64, UC_HOOK_CODE, UC_MODE_ARM, Uc
    from unicorn.arm64_const import (
        UC_ARM64_REG_ELR_EL1,
        UC_ARM64_REG_ESR_EL1,
        UC_ARM64_REG_PC,
        UC_ARM64_REG_SP,
        UC_ARM64_REG_X0,
        UC_ARM64_REG_X1,
        UC_ARM64_REG_X2,
        UC_ARM64_REG_X16,
        UC_ARM64_REG_X17,
    )
except ImportError:  # pragma: no cover - optional host verification dependency
    Uc = None


class DefaultLinuxProfileTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        # Synthetic fixture: no Apple firmware is needed or redistributed.
        source = bytearray(candidate.IMAGE_SIZE)
        for offset, (expected, _replacement) in candidate.PATCHES.items():
            struct.pack_into("<I", source, offset, expected)
        struct.pack_into("<I", source, 0x3FD6C, 0x97FFFE21)
        struct.pack_into("<I", source, candidate.MODE0_TABLE_ENTRY,
                         candidate.MODE0_TABLE_EXPECTED)
        struct.pack_into("<I", source, candidate.OTHER_MODE_TABLE_ENTRY,
                         candidate.OTHER_MODE_TABLE_EXPECTED)
        struct.pack_into("<I", source, candidate.CLEANUP_CALL,
                         candidate.CLEANUP_CALL_WORD)
        struct.pack_into("<I", source, candidate.PRESERVED_PRECALL,
                         candidate.PRESERVED_PRECALL_WORD)
        struct.pack_into("<I", source, candidate.SVC7_CALL,
                         candidate.SVC7_EXPECTED)
        struct.pack_into("<I", source, candidate.LOWER_EL_SYNC_VECTOR,
                         candidate.LOWER_EL_SYNC_VECTOR_WORD)
        cls.source = bytes(source)
        cls.digest_patch = patch.object(
            candidate, "IMAGE_SHA256", hashlib.sha256(cls.source).hexdigest())
        cls.digest_patch.start()
        cls.addClassCleanup(cls.digest_patch.stop)
        cls.baseline = candidate.build_image(cls.source)
        cls.patched = candidate.build_image(
            cls.source, skip_mode0_cleanup_helper=True)

    def test_default_profile_skips_platform_quiesce(self) -> None:
        self.assertEqual(len(self.baseline), candidate.IMAGE_SIZE)
        self.assertNotEqual(self.baseline, self.source)
        self.assertEqual(
            struct.unpack_from("<I", self.baseline, 0x5F59C)[0],
            0xD503201F,
        )
        self.assertEqual(
            struct.unpack_from("<I", self.baseline,
                               candidate.CLEANUP_CALL)[0],
            candidate.CLEANUP_CALL_WORD,
        )

    def test_rejects_changed_platform_quiesce_call(self) -> None:
        altered = bytearray(self.source)
        struct.pack_into("<I", altered, 0x5F59C, 0xD503201F)
        with patch.object(candidate, "IMAGE_SHA256",
                          hashlib.sha256(altered).hexdigest()):
            with self.assertRaisesRegex(ValueError, "0x5f59c"):
                candidate.build_image(bytes(altered))

    def test_only_mode0_switch_entry_skips_shared_cleanup_path(self) -> None:
        self.assertEqual(
            struct.unpack_from("<I", self.patched,
                               candidate.MODE0_TABLE_ENTRY)[0],
            candidate.CAVE - candidate.DISPATCH_BASE,
        )
        self.assertEqual(
            struct.unpack_from("<I", self.patched,
                               candidate.OTHER_MODE_TABLE_ENTRY)[0],
            candidate.OTHER_MODE_TABLE_EXPECTED,
        )
        self.assertEqual(struct.unpack_from("<I", self.patched,
                                            candidate.CLEANUP_CALL)[0],
                         candidate.CLEANUP_CALL_WORD)
        self.assertEqual(struct.unpack_from("<I", self.patched, 0x3FD6C)[0],
                         0x97FFFE21)  # mode-5 cleanup call remains intact
        expected_cave = (
            candidate._branch(candidate.CAVE, 0x42320, link=True),
            0x52800014,
            0x52800015,
            0x52800000,
            candidate._branch(candidate.CAVE + 16,
                              candidate.MODE_CONTINUATION),
        )
        self.assertEqual(
            struct.unpack_from(f"<{candidate.CAVE_WORDS}I", self.patched,
                               candidate.CAVE),
            expected_cave,
        )
        allowed = set(range(candidate.MODE0_TABLE_ENTRY,
                            candidate.MODE0_TABLE_ENTRY + 4))
        allowed.update(range(candidate.CAVE,
                              candidate.CAVE + candidate.CAVE_WORDS * 4))
        for offset in candidate.PATCHES:
            allowed.update(range(offset, offset + 4))
        changed = {i for i, (old, new) in enumerate(zip(self.source, self.patched))
                   if old != new}
        self.assertLessEqual(changed, allowed)
        self.assertEqual(len(self.patched), candidate.IMAGE_SIZE)

    def test_rejects_changed_switch_entry_or_nonempty_cave(self) -> None:
        altered = bytearray(self.source)
        struct.pack_into("<I", altered, candidate.MODE0_TABLE_ENTRY, 0)
        with patch.object(candidate, "IMAGE_SHA256",
                          hashlib.sha256(altered).hexdigest()):
            with self.assertRaisesRegex(ValueError, "mode-0 switch entry"):
                candidate.build_image(bytes(altered),
                                      skip_mode0_cleanup_helper=True)
        altered = bytearray(self.source)
        altered[candidate.CAVE] = 1
        with patch.object(candidate, "IMAGE_SHA256",
                          hashlib.sha256(altered).hexdigest()):
            with self.assertRaisesRegex(ValueError, "cave is not zero-filled"):
                candidate.build_image(bytes(altered),
                                      skip_mode0_cleanup_helper=True)

    def test_rejects_changed_lower_el_vector_entry(self) -> None:
        altered = bytearray(self.source)
        struct.pack_into("<I", altered, candidate.LOWER_EL_SYNC_VECTOR, 0)
        with patch.object(candidate, "IMAGE_SHA256",
                          hashlib.sha256(altered).hexdigest()):
            with self.assertRaisesRegex(ValueError,
                                        "lower-EL sync vector"):
                candidate.build_image(
                    bytes(altered), skip_mode0_cleanup_helper=True,
                    capture_framebuffer=True)

    def test_rejects_noncanonical_image(self) -> None:
        with self.assertRaisesRegex(ValueError, "canonical real D321AP iBSS"):
            candidate.build_image(self.source[:-4],
                                  skip_mode0_cleanup_helper=True)

    def test_optional_framebuffer_snapshot_hooks_pre_svc7(self) -> None:
        captured = candidate.build_image(
            self.source, skip_mode0_cleanup_helper=True,
            capture_framebuffer=True)
        stub = candidate.assemble_snapshot_stub()
        self.assertEqual(
            struct.unpack_from("<I", captured, candidate.SVC7_CALL)[0],
            candidate._branch(candidate.SVC7_CALL,
                              candidate.SNAPSHOT_STUB_ADDRESS),
        )
        self.assertEqual(
            captured[candidate.SNAPSHOT_CAVE:
                     candidate.SNAPSHOT_CAVE + len(stub)], stub)
        self.assertEqual(
            struct.unpack_from("<I", stub, stub.index(
                struct.pack("<I", candidate.SVC7_EXPECTED)))[0],
            candidate.SVC7_EXPECTED,
        )
        x2_check = struct.pack("<I", 0xF100045F)  # cmp x2,#1
        x2_check_at = stub.index(x2_check)
        following = struct.unpack_from("<I", stub, x2_check_at + 4)[0]
        self.assertEqual(following & 0xFF00001F, 0x54000001)  # b.ne
        imm19 = (following >> 5) & 0x7FFFF
        if imm19 & (1 << 18):
            imm19 -= 1 << 19
        svc_at = stub.index(struct.pack("<I", candidate.SVC7_EXPECTED))
        self.assertEqual(x2_check_at + 4 + (imm19 << 2), svc_at)
        self.assertEqual(
            captured[candidate.SNAPSHOT_CAVE + len(stub):
                     candidate.SNAPSHOT_CAVE_END],
            bytes(candidate.SNAPSHOT_CAVE_CAPACITY - len(stub)),
        )
        handler_offset = candidate.assemble_snapshot_artifact()[1]
        handler_address = candidate.SNAPSHOT_STUB_ADDRESS + handler_offset
        self.assertLess(handler_address, candidate.SNAPSHOT_CAVE_END)
        self.assertEqual(
            struct.unpack_from("<I", captured,
                               candidate.LOWER_EL_SYNC_VECTOR)[0],
            candidate._branch(candidate.LOWER_EL_SYNC_VECTOR,
                              handler_address),
        )
        self.assertEqual(
            struct.unpack_from("<I", self.source,
                               candidate.LOWER_EL_SYNC_VECTOR)[0],
            candidate.LOWER_EL_SYNC_VECTOR_WORD,
        )
        # SVC #7 is at raw 0x5f60c. If it returns, continue at the original
        # instruction using iBSS's runtime base, not the raw file offset.
        self.assertIn(struct.pack("<Q", 0x19C0AF610), stub)
        self.assertNotIn(struct.pack("<Q", 0x0005F610), stub)
        allowed = set(range(candidate.MODE0_TABLE_ENTRY,
                            candidate.MODE0_TABLE_ENTRY + 4))
        allowed.update(range(candidate.CAVE,
                              candidate.CAVE + candidate.CAVE_WORDS * 4))
        allowed.update(range(candidate.SVC7_CALL, candidate.SVC7_CALL + 4))
        allowed.update(range(candidate.SNAPSHOT_CAVE,
                              candidate.SNAPSHOT_CAVE + len(stub)))
        allowed.update(range(candidate.LOWER_EL_SYNC_VECTOR,
                              candidate.LOWER_EL_SYNC_VECTOR + 4))
        for offset in candidate.PATCHES:
            allowed.update(range(offset, offset + 4))
        changed = {i for i, (old, new) in enumerate(zip(self.source, captured))
                   if old != new}
        self.assertLessEqual(changed, allowed)

    @unittest.skipUnless(Uc is not None, "unicorn is not installed")
    def test_abort_vector_recovers_hook_data_abort_and_forwards_svc(self):
        runtime_base = 0x19C050000
        code = runtime_base + candidate.SNAPSHOT_STUB_ADDRESS
        stub, handler_offset = candidate.assemble_snapshot_artifact()
        handler = code + handler_offset
        continuation = runtime_base + candidate.LOWER_EL_SYNC_VECTOR + 4
        payload = 0x802000000
        stack = 0x100800
        svc_offset = stub.index(struct.pack("<I", candidate.SVC7_EXPECTED))
        svc_pc = code + svc_offset

        def run_vector(esr, elr):
            uc = Uc(UC_ARCH_ARM64, UC_MODE_ARM)
            uc.mem_map(code & ~0xFFF, 0x1000)
            uc.mem_map(stack & ~0xFFF, 0x1000)
            uc.mem_map(payload, 0x20000)
            uc.mem_write(code, stub)
            uc.mem_write(continuation, bytes.fromhex("1f2003d5"))
            uc.mem_write(payload + 0x10000,
                         struct.pack("<IIII", 0x31424658, 2, 96, 0) +
                         bytes(80))
            uc.reg_write(UC_ARM64_REG_SP, stack)
            uc.reg_write(UC_ARM64_REG_X0, payload)
            uc.reg_write(UC_ARM64_REG_X1, 0)
            uc.reg_write(UC_ARM64_REG_X2, 1)
            uc.reg_write(UC_ARM64_REG_X16, 0x16161616)
            uc.reg_write(UC_ARM64_REG_X17, 0x17171717)
            uc.reg_write(UC_ARM64_REG_ESR_EL1, esr)
            uc.reg_write(UC_ARM64_REG_ELR_EL1, elr)

            stops = {continuation, svc_pc}
            uc.hook_add(
                UC_HOOK_CODE,
                lambda emu, address, _size, _user:
                emu.emu_stop() if address in stops else None)
            uc.emu_start(handler, 0, count=256)
            return uc

        with self.subTest("lower-EL data abort in capture code resumes at SVC"):
            fault_pc = code + 0x20
            uc = run_vector(0x24 << 26, fault_pc)
            self.assertEqual(uc.reg_read(UC_ARM64_REG_PC), svc_pc)
            self.assertEqual(tuple(uc.reg_read(register) for register in
                                   (UC_ARM64_REG_X0, UC_ARM64_REG_X1,
                                    UC_ARM64_REG_X2)),
                             (payload, 0, 1))

        with self.subTest("SVC exception forwards to stock vector"):
            uc = run_vector(0x15 << 26, code + 0x20)
            self.assertEqual(uc.reg_read(UC_ARM64_REG_PC), continuation)
            self.assertEqual(uc.reg_read(UC_ARM64_REG_X16), 0x16161616)
            self.assertEqual(uc.reg_read(UC_ARM64_REG_X17), 0x17171717)

        with self.subTest("DABT outside capture code forwards to stock vector"):
            uc = run_vector(0x24 << 26, code + len(stub) + 0x100)
            self.assertEqual(uc.reg_read(UC_ARM64_REG_PC), continuation)
            self.assertEqual(uc.reg_read(UC_ARM64_REG_X16), 0x16161616)
            self.assertEqual(uc.reg_read(UC_ARM64_REG_X17), 0x17171717)

        with self.subTest("DABT after SVC is not swallowed by capture guard"):
            uc = run_vector(0x24 << 26, svc_pc + 4)
            self.assertEqual(uc.reg_read(UC_ARM64_REG_PC), continuation)
            self.assertEqual(uc.reg_read(UC_ARM64_REG_X16), 0x16161616)
            self.assertEqual(uc.reg_read(UC_ARM64_REG_X17), 0x17171717)

    @unittest.skipUnless(Uc is not None, "unicorn is not installed")
    def test_abort_at_unmapped_descriptor_load_keeps_mailbox_unpublished(self):
        runtime_base = 0x19C050000
        code = runtime_base + candidate.SNAPSHOT_STUB_ADDRESS
        handler_offset = candidate.assemble_snapshot_artifact()[1]
        handler = code + handler_offset
        mailbox = 0x802010000
        payload = 0x802000000
        stack = 0x100800
        globals_base = 0x19C28E000
        himem_base = 0x19C28F000
        descriptor = 0x19C210000  # valid logical bounds, deliberately unmapped
        descriptor_low = 0x19C200000
        descriptor_high = 0x19C220000
        allocator_records = 0x19C2736F8

        uc = Uc(UC_ARCH_ARM64, UC_MODE_ARM)
        for page in (code & ~0xFFF, stack & ~0xFFF, globals_base, himem_base,
                     allocator_records & ~0xFFF):
            uc.mem_map(page, 0x1000)
        uc.mem_map(payload, 0x20000)
        stub = candidate.assemble_snapshot_stub()
        uc.mem_write(code, stub)
        uc.mem_write(mailbox, struct.pack("<IIII", 0x31424658, 2, 96, 0) +
                     bytes(80))
        uc.mem_write(globals_base + 0xAD8,
                     struct.pack("<QQQQ", descriptor, descriptor_low,
                                 descriptor_high, 0x19C230000))
        uc.mem_write(himem_base + 0xB18,
                     struct.pack("<QQQ", allocator_records,
                                 allocator_records,
                                 allocator_records + 0x40 * 30))
        uc.mem_write(himem_base + 0xAC0, struct.pack("<I", 30))
        for index in range(30):
            class_id = 0x0E if index == 6 else 0x20 + index
            base = 0x860000000 if index == 6 else 0
            size = 0x10000000 if index == 6 else 0
            uc.mem_write(allocator_records + 0x40 * index,
                         struct.pack("<IIQQ", class_id, 0, base, size))

        # The descriptor page is deliberately unmapped. Run to the exact LDR
        # that would fault, then inject ESR/ELR and enter the assembled vector
        # handler; Unicorn does not model EL1 exception entry.
        fault_pc = code + 0xA4  # ldr x15,[x11,#0x1a0]
        self.assertEqual(struct.unpack_from("<I", stub, 0xA4)[0], 0xF940D16F)
        svc_pc = code + stub.index(struct.pack("<I", candidate.SVC7_EXPECTED))
        uc.hook_add(UC_HOOK_CODE,
                    lambda emu, address, _size, _user:
                    emu.emu_stop() if address == svc_pc else None)
        uc.reg_write(UC_ARM64_REG_SP, stack)
        uc.reg_write(UC_ARM64_REG_X0, payload)
        uc.reg_write(UC_ARM64_REG_X1, 0)
        uc.reg_write(UC_ARM64_REG_X2, 1)
        uc.emu_start(code, fault_pc, count=20000)
        self.assertEqual(uc.reg_read(UC_ARM64_REG_PC), fault_pc)
        self.assertNotIn(descriptor & ~0xFFF,
                         [start for start, _end, _perms in uc.mem_regions()])
        uc.reg_write(UC_ARM64_REG_ELR_EL1, fault_pc)
        uc.reg_write(UC_ARM64_REG_ESR_EL1, 0x24 << 26)
        uc.reg_write(UC_ARM64_REG_PC, handler)
        uc.emu_start(handler, 0, count=20000)

        self.assertEqual(uc.reg_read(UC_ARM64_REG_PC), svc_pc)
        self.assertEqual(tuple(uc.reg_read(register) for register in
                               (UC_ARM64_REG_X0, UC_ARM64_REG_X1,
                                UC_ARM64_REG_X2)), (payload, 0, 1))
        self.assertEqual(
            struct.unpack("<I", uc.mem_read(mailbox + 12, 4))[0], 0,
            "a modeled abort at an unmapped metadata load must not publish")

    def test_snapshot_hook_requires_mode0_cleanup_bypass(self) -> None:
        with self.assertRaisesRegex(ValueError, "requires --skip-mode0"):
            candidate.build_image(self.source, capture_framebuffer=True)


    def _run_snapshot_hook(self, *, request=(0x802000000, 0, 1),
                           valid_header=True, valid_descriptor=True,
                           include_himem=True):
        runtime_base = 0x19C050000
        code = runtime_base + candidate.SNAPSHOT_STUB_ADDRESS
        mailbox = 0x802010000
        global_page = 0x19C28E000
        himem_page = 0x19C28F000
        descriptor = 0x19C210000 if valid_descriptor else 0x7000000000
        descriptor_low = 0x19C200000 if valid_descriptor else descriptor + 0x1000
        descriptor_high = 0x19C220000 if valid_descriptor else descriptor + 0x2000
        allocator_records = 0x19C2736F8
        records = [(0x20 + index, 0, 0) for index in range(30)]
        records[6] = ((0x0E if include_himem else 0x13),
                      0x860000000 if include_himem else 0xFFFFFFFFFFFFFFFF,
                      0x10000000 if include_himem else 0xFFFFFFFFFFFFFFFF)
        records[16] = (0x13, 0x860100000, 0x1000)

        uc = Uc(UC_ARCH_ARM64, UC_MODE_ARM)
        pages = {
            code & ~0xFFF,
            mailbox & ~0xFFF,
            global_page,
            himem_page,
            allocator_records & ~0xFFF,
        }
        if valid_descriptor:
            pages.add(descriptor & ~0xFFF)
        for page in pages:
            uc.mem_map(page, 0x1000)
        stub = candidate.assemble_snapshot_stub()
        uc.mem_write(code, stub)

        header = struct.pack(
            "<IIII", 0x31424658 if valid_header else 0, 2, 96, 0)
        uc.mem_write(mailbox, header + bytes(96 - len(header)))
        uc.mem_write(global_page + 0xAD8,
                     struct.pack("<QQQQ", descriptor, descriptor_low,
                                 descriptor_high, 0x19C230000))

        uc.mem_write(himem_page + 0xB18, struct.pack("<Q", allocator_records))
        uc.mem_write(himem_page + 0xB20,
                     struct.pack("<QQ", allocator_records,
                                 allocator_records + 0x40 * 30))
        uc.mem_write(himem_page + 0xAC0,
                     struct.pack("<I", len(records)))
        for index, (class_id, base, size) in enumerate(records):
            uc.mem_write(allocator_records + 0x40 * index,
                         struct.pack("<IIQQ", class_id, 0, base, size))

        if valid_descriptor:
            uc.mem_write(descriptor + 0x04, struct.pack("<II", 8, 32))
            uc.mem_write(descriptor + 0x14,
                         struct.pack("<III", 1125, 2436, 4544))
            uc.mem_write(descriptor + 0x1A0, struct.pack("<Q", 0x860001000))

        svc_offset = stub.index(struct.pack("<I", candidate.SVC7_EXPECTED))
        svc_pc = code + svc_offset
        trace = []

        def stop_before_svc(emu, address, _size, _user):
            trace.append(address)
            if address == svc_pc:
                emu.emu_stop()

        uc.hook_add(UC_HOOK_CODE, stop_before_svc)
        for register, value in zip(
                (UC_ARM64_REG_X0, UC_ARM64_REG_X1, UC_ARM64_REG_X2), request):
            uc.reg_write(register, value)
        uc.emu_start(code, 0, count=20000)
        self.assertEqual(uc.reg_read(UC_ARM64_REG_PC), svc_pc)
        self._snapshot_trace = trace
        return uc, mailbox, svc_pc

    @unittest.skipUnless(Uc is not None, "unicorn is not installed")
    def test_snapshot_hook_captures_bounded_metadata_and_preserves_svc_abi(self):
        uc, mailbox, svc_pc = self._run_snapshot_hook()
        self.assertEqual(
            struct.unpack("<I", uc.mem_read(mailbox + 12, 4))[0], 1,
            f"snapshot path stopped early at {[hex(pc) for pc in self._snapshot_trace[-8:]]}")
        expected = {
            16: 0x19C210000,
            24: 0x19C200000,
            32: 0x19C220000,
            40: 0x19C230000,
            48: 0x860001000,
            56: 0x860000000,
            64: 0x10000000,
        }
        for offset, value in expected.items():
            self.assertEqual(
                struct.unpack("<Q", uc.mem_read(mailbox + offset, 8))[0],
                value,
            )
        self.assertEqual(
            struct.unpack("<IIIII", uc.mem_read(mailbox + 72, 20)),
            (8, 32, 1125, 2436, 4544),
        )
        self.assertEqual(tuple(uc.reg_read(register) for register in
                               (UC_ARM64_REG_X0, UC_ARM64_REG_X1,
                                UC_ARM64_REG_X2)),
                         (0x802000000, 0, 1))

        continuation = 0x19C0AF610
        uc.mem_map(continuation & ~0xFFF, 0x1000)
        uc.mem_write(continuation, bytes.fromhex("1f2003d5"))  # NOP
        uc.hook_add(UC_HOOK_CODE,
                    lambda emu, address, _size, _user:
                    emu.emu_stop() if address == continuation else None)
        uc.reg_write(UC_ARM64_REG_PC, svc_pc + 4)  # model SVC #7 returning
        uc.emu_start(svc_pc + 4, 0, count=4)
        self.assertEqual(uc.reg_read(UC_ARM64_REG_PC), continuation)

    @unittest.skipUnless(Uc is not None, "unicorn is not installed")
    def test_snapshot_hook_rejects_bad_route_and_descriptor_before_dereference(self):
        uc, mailbox, _ = self._run_snapshot_hook(request=(0x802000000, 1, 1))
        self.assertEqual(
            struct.unpack("<I", uc.mem_read(mailbox + 12, 4))[0], 0)

        uc, mailbox, _ = self._run_snapshot_hook(valid_descriptor=False)
        self.assertEqual(
            struct.unpack("<I", uc.mem_read(mailbox + 12, 4))[0], 0)
        self.assertEqual(
            struct.unpack("<Q", uc.mem_read(mailbox + 16, 8))[0],
            0x7000000000,
        )

        uc, mailbox, _ = self._run_snapshot_hook(valid_header=False)
        self.assertEqual(
            struct.unpack("<I", uc.mem_read(mailbox + 12, 4))[0], 0)

        uc, mailbox, _ = self._run_snapshot_hook(include_himem=False)
        self.assertEqual(
            struct.unpack("<I", uc.mem_read(mailbox + 12, 4))[0], 0)


class InputDirectoryTests(unittest.TestCase):
    def test_requires_exactly_one_input_file(self):
        with tempfile.TemporaryDirectory() as directory:
            input_dir = Path(directory)
            (input_dir / "README.md").write_text("input instructions\n")
            with self.assertRaisesRegex(ValueError, "exactly one"):
                candidate.load_supported_input(input_dir)

            (input_dir / "ibss.raw").write_bytes(b"supported-fixture")
            with patch.object(candidate, "IMAGE_SIZE", len(b"supported-fixture")), \
                    patch.object(candidate, "IMAGE_SHA256",
                                 hashlib.sha256(b"supported-fixture").hexdigest()):
                data, path = candidate.load_supported_input(input_dir)
            self.assertEqual(path.name, "ibss.raw")
            self.assertEqual(data, b"supported-fixture")

            (input_dir / "extra.bin").write_bytes(b"not allowed")
            with self.assertRaisesRegex(ValueError, "exactly one"):
                candidate.load_supported_input(input_dir)

    def test_rejects_wrong_filename_and_unsupported_image(self):
        with tempfile.TemporaryDirectory() as directory:
            input_dir = Path(directory)
            (input_dir / "other.raw").write_bytes(b"x")
            with self.assertRaisesRegex(ValueError, "named 'ibss.raw'"):
                candidate.load_supported_input(input_dir)

            (input_dir / "other.raw").rename(input_dir / "ibss.raw")
            with self.assertRaisesRegex(ValueError, "unsupported iBSS"):
                candidate.load_supported_input(input_dir)


class OutputSafetyTests(unittest.TestCase):
    def test_rejects_output_path_equal_to_input(self):
        with tempfile.TemporaryDirectory() as directory:
            source = Path(directory) / "ibss.raw"
            source.write_bytes(b"source")
            with self.assertRaisesRegex(ValueError, "refusing to overwrite"):
                candidate.ensure_output_is_not_input(source, source)

    def test_rejects_symlink_and_hardlink_to_input(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            source = root / "ibss.raw"
            source.write_bytes(b"source")

            symlink = root / "symlink.raw"
            symlink.symlink_to(source)
            with self.assertRaisesRegex(ValueError, "refusing to overwrite"):
                candidate.ensure_output_is_not_input(source, symlink)

            hardlink = root / "hardlink.raw"
            os.link(source, hardlink)
            with self.assertRaisesRegex(ValueError, "refusing to overwrite"):
                candidate.ensure_output_is_not_input(source, hardlink)


if __name__ == "__main__":
    unittest.main()
