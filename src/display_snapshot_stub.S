/*
 * Optional pre-SVC-7 framebuffer metadata snapshot hook.
 * Linked at 0x0c61bc and copied into the verified iBSS zero cave.
 * x0-x2 are preserved for the original SVC-7 service ABI.
 */

.text
.align 2
.global ibss_display_snapshot_stub
ibss_display_snapshot_stub:
    /* Recovery raw-go ABI: target 0x802000000, x1 == 0, SVC mode x2 == 1. */
    movz    x9, #0x0200, lsl #16
    movk    x9, #0x0008, lsl #32
    cmp     x0, x9
    b.ne    .Lsvc7
    cbnz    x1, .Lsvc7
    cmp     x2, #1
    b.ne    .Lsvc7

    /* Mailbox is part of the framebuffer XSBOOT image at +0x10000. */
    add     x17, x0, #0x10, lsl #12
    ldr     w9, [x17, #0]
    movz    w10, #0x4658
    movk    w10, #0x3142, lsl #16
    cmp     w9, w10
    b.ne    .Lsvc7
    ldr     w9, [x17, #4]
    cmp     w9, #2
    b.ne    .Lsvc7
    ldr     w9, [x17, #8]
    cmp     w9, #96
    b.ne    .Lsvc7

    /* Do not expose an old/partial snapshot if any validation fails. */
    str     wzr, [x17, #12]

    /* Read descriptor + allocator-returned object bounds from live iBSS. */
    movz    x9, #0xead8
    movk    x9, #0x9c28, lsl #16
    movk    x9, #0x0001, lsl #32
    ldr     x11, [x9]
    ldp     x12, x13, [x9, #8]
    ldr     x14, [x9, #24]
    stp     x11, x12, [x17, #16]
    stp     x13, x14, [x17, #32]

    cbz     x11, .Lsvc7
    tst     x11, #7
    b.ne    .Lsvc7
    cmp     x12, x13
    b.hs    .Lsvc7
    cmp     x11, x12
    b.lo    .Lsvc7
    add     x15, x11, #0x1a8
    cmp     x15, x11
    b.lo    .Lsvc7
    cmp     x15, x13
    b.hi    .Lsvc7

    /* Snapshot only fields statically identified in the descriptor. */
    ldr     x15, [x11, #0x1a0]
    str     x15, [x17, #48]

    /* FUN_9be18/FUN_419b0 set these iBSS-relative globals. The
     * 0x40-stride Himem registry is the in-image table at raw 0x2236f8;
     * do not confuse ADRP's raw page operand 0x23f000 with 0x23f000000. */
    movz    x16, #0xfac0
    movk    x16, #0x9c28, lsl #16
    movk    x16, #0x0001, lsl #32
    ldr     w13, [x16]
    cmp     w13, #30              /* FUN_419b0 initializes 30 records */
    b.ne    .Lsvc7
    add     x16, x16, #0x58       /* cursor global at raw 0x23fb18 */
    ldp     x9, x10, [x16]        /* cursor, low bound */
    ldr     x11, [x16, #0x10]     /* high bound */
    movz    x14, #0x36f8
    movk    x14, #0x9c27, lsl #16
    movk    x14, #0x0001, lsl #32 /* runtime base + raw 0x2236f8 */
    cmp     x9, x14
    b.ne    .Lsvc7
    cmp     x10, x14
    b.ne    .Lsvc7
    add     x15, x14, #0x780      /* 30 records * 0x40 */
    cmp     x11, x15
    b.ne    .Lsvc7
    mov     x9, x14

.Lfind_display_region:
    ldr     w14, [x9]
    cmp     w14, #0x0e
    b.eq    .Ldisplay_region_found
    add     x9, x9, #0x40
    subs    w13, w13, #1
    b.ne    .Lfind_display_region
    b       .Lsvc7

.Ldisplay_region_found:
    ldp     x14, x15, [x9, #8]
    cbz     x14, .Lsvc7
    cbz     x15, .Lsvc7
    adds    x12, x14, x15
    b.cs    .Lsvc7
    stp     x14, x15, [x17, #56]
    ldr     x11, [x17, #16]
    ldr     w9, [x11, #0x04]
    ldr     w10, [x11, #0x08]
    stp     w9, w10, [x17, #72]
    ldp     w9, w10, [x11, #0x14]
    stp     w9, w10, [x17, #80]
    ldr     w9, [x11, #0x1c]
    str     w9, [x17, #88]
    str     wzr, [x17, #92]

    /* Publish last: XSBOOT accepts only a committed mailbox. */
    mov     w9, #1
    str     w9, [x17, #12]
    dsb     sy

.Lcapture_code_end:
.Lsvc7:
    .inst   0xd40000e1              /* svc #7, original x0-x2 unchanged */
    ldr     x9, =0x19c0af610        /* iBSS runtime address: base + raw 0x5f610 */
    br      x9

    .ltorg

.Labort_resume:
    /* Skip capture; the freshly uploaded mailbox still has state=0. */
    b       .Lsvc7

.balign 16
.global ibss_display_abort_handler
ibss_display_abort_handler:
    /* VBAR+0x400 lower-EL AArch64 synchronous vector detour. */
    stp     x0, x1, [sp]            /* original vector's first instruction */
    stp     x16, x17, [sp, #0x80]   /* scratch space later saved by original */
    mrs     x16, esr_el1
    ubfx    w17, w16, #26, #6
    cmp     w17, #0x24              /* lower-EL data abort only */
    b.ne    .Labort_unhandled
    mrs     x16, elr_el1
    adr     x17, ibss_display_snapshot_stub
    cmp     x16, x17
    b.lo    .Labort_unhandled
    adr     x17, .Lcapture_code_end
    cmp     x16, x17
    b.hs    .Labort_unhandled

    /* Leave the saved SVC tuple untouched; return to the original SVC path. */
    adr     x16, .Labort_resume
    msr     elr_el1, x16
    isb
    eret

.Labort_unhandled:
    ldp     x16, x17, [sp, #0x80]
    b       ibss_lower_el_sync_vector_continue
