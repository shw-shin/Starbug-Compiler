/*
 * bundle_gap_probe.S: is a scalar NOP needed between consecutive Starbug bundles?
 *
 * Each variant runs the same 8-instruction dependency pattern in a loop:
 *   bundle A: t0+=a2   t1+=a3   t2^=a4   t3+=a5      (no RAW/WAW inside)
 *   bundle B: a2+=t1   a3+=t2   a4+=t3   a5+=t0      (every lane reads a lane of A)
 * so B depends on A across all four lanes, with nothing in between (or a NOP).
 *
 * void variant(uint32_t st[10], uint32_t n)
 *   st[0..7] = t0,t1,t2,t3,a2,a3,a4,a5 (in/out), st[8] = store target, n >= 1
 *
 * The loop body is 64-byte aligned and shorter than 64 bytes, so no bundle crosses
 * an I-cache line (ifu.sv rejects those). The body is assembled with norvc so its
 * size is fixed; the hint is emitted as a raw c.li x0,4 (0x4011).
 */
    .option norvc

    .macro HINT4
    .hword 0x4011          /* c.li x0, 4 */
    .endm
    .macro CNOP
    .hword 0x0001          /* c.nop */
    .endm

    .macro LOAD_STATE
    lw t0, 0(a0)
    lw t1, 4(a0)
    lw t2, 8(a0)
    lw t3, 12(a0)
    lw a2, 16(a0)
    lw a3, 20(a0)
    lw a4, 24(a0)
    lw a5, 28(a0)
    addi a6, a0, 32
    .endm

    .macro STORE_STATE
    sw t0, 0(a0)
    sw t1, 4(a0)
    sw t2, 8(a0)
    sw t3, 12(a0)
    sw a2, 16(a0)
    sw a3, 20(a0)
    sw a4, 24(a0)
    sw a5, 28(a0)
    ret
    .endm

    .macro A_OPS
    add t0, t0, a2
    add t1, t1, a3
    xor t2, t2, a4
    add t3, t3, a5
    .endm

    .macro B_OPS
    add a2, a2, t1
    add a3, a3, t2
    add a4, a4, t3
    add a5, a5, t0
    .endm

    .macro B_STORE_OPS     /* lane 0 stores A's lane-3 result instead of a2 += t1 */
    sw  t3, 0(a6)
    add a3, a3, t2
    add a4, a4, t3
    add a5, a5, t0
    .endm

    .macro FN name
    .text
    .globl \name
    .type \name, @function
    .balign 64
\name:
    .endm

    /* 1. back-to-back bundles, no separator */
    FN v_back_to_back
    LOAD_STATE
    j 1f
    .balign 64
1:  HINT4
    A_OPS
    HINT4
    B_OPS
    addi a1, a1, -1
    bnez a1, 1b
    STORE_STATE

    /* 2. 4-byte nop between bundles */
    FN v_nop_between
    LOAD_STATE
    j 1f
    .balign 64
1:  HINT4
    A_OPS
    nop
    HINT4
    B_OPS
    addi a1, a1, -1
    bnez a1, 1b
    STORE_STATE

    /* 3. 2-byte c.nop between bundles */
    FN v_cnop_between
    LOAD_STATE
    j 1f
    .balign 64
1:  HINT4
    A_OPS
    CNOP
    HINT4
    B_OPS
    addi a1, a1, -1
    bnez a1, 1b
    STORE_STATE

    /* 4. scalar: same instructions, no hints */
    FN v_scalar
    LOAD_STATE
    j 1f
    .balign 64
1:  A_OPS
    B_OPS
    addi a1, a1, -1
    bnez a1, 1b
    STORE_STATE

    /* 5. back-to-back, B lane 0 is a store of A's lane-3 result */
    FN v_back_to_back_store
    LOAD_STATE
    j 1f
    .balign 64
1:  HINT4
    A_OPS
    HINT4
    B_STORE_OPS
    addi a1, a1, -1
    bnez a1, 1b
    STORE_STATE

    /* 6. scalar version of 5 */
    FN v_scalar_store
    LOAD_STATE
    j 1f
    .balign 64
1:  A_OPS
    B_STORE_OPS
    addi a1, a1, -1
    bnez a1, 1b
    STORE_STATE
