/*
 * div_probe.S (plan 3.4): do divides and multiplies in worker lanes give correct
 * results, and what do they cost?
 *
 * RTL (wallypipelinedcore.sv:635-636): every lane has its own integer divider and
 * FPU; their busy signals are ORed into one core-wide Execute stall. Expectation:
 * a divide costs the same stall in any lane, and two divides in one bundle overlap.
 *
 * void v_x(uint32_t st[10], uint32_t n)
 *   st[0..3] = t0..t3 (in/out), st[4..7] = a2..a5 (inputs), st[8..9] = fa0, fa1 bits
 * The loop body is 64-byte aligned and shorter than 64 bytes (no line crossing).
 * Cycles per iteration = (mcycle(N2) - mcycle(N1)) / (N2 - N1), from the C harness.
 */
    .option norvc

    .macro HINT n
    .hword 0x4001 | (\n << 2)
    .endm
    .macro FN name
    .text
    .globl \name
    .type \name, @function
    .balign 64
\name:
    lw t0, 0(a0)
    lw t1, 4(a0)
    lw t2, 8(a0)
    lw t3, 12(a0)
    lw a2, 16(a0)
    lw a3, 20(a0)
    lw a4, 24(a0)
    lw a5, 28(a0)
    flw fa0, 32(a0)
    flw fa1, 36(a0)
    j 1f
    .balign 64
1:
    .endm
    .macro DONE
    addi a1, a1, -1
    bnez a1, 1b
    sw t0, 0(a0)
    sw t1, 4(a0)
    sw t2, 8(a0)
    sw t3, 12(a0)
    ret
    .endm

    /* the four ops of each pattern, in lane order */
    .macro ADDS3                   /* three independent accumulations */
    add t1, t1, a4
    add t2, t2, a5
    xor t3, t3, a4
    .endm

    /* A. one div, scalar and in lanes 0, 1, 3 */
    FN v_div_scalar
    div t0, a2, a3
    ADDS3
    DONE

    FN v_div_l0
    HINT 4
    div t0, a2, a3
    ADDS3
    DONE

    FN v_div_l1
    HINT 4
    add t1, t1, a4
    div t0, a2, a3
    add t2, t2, a5
    xor t3, t3, a4
    DONE

    FN v_div_l3
    HINT 4
    ADDS3
    div t0, a2, a3
    DONE

    /* B. two divider ops in one bundle (lanes 1 and 2), and scalar */
    FN v_div2_scalar
    add t1, t1, a4
    div t0, a2, a3
    rem t2, a4, a3
    xor t3, t3, a4
    DONE

    FN v_div2_l12
    HINT 4
    add t1, t1, a4
    div t0, a2, a3
    rem t2, a4, a3
    xor t3, t3, a4
    DONE

    /* C. three multiplies in lanes 1-3, and scalar */
    FN v_mul3_scalar
    add t1, t1, a4
    mul t0, a2, a3
    mul t2, a4, a5
    mul t3, a3, a5
    DONE

    FN v_mul3_l123
    HINT 4
    add t1, t1, a4
    mul t0, a2, a3
    mul t2, a4, a5
    mul t3, a3, a5
    DONE

    /* D. one fdiv.s, scalar and in lane 1 (result moved to t0 after the loop) */
    FN v_fdiv_scalar
    fdiv.s ft0, fa0, fa1
    ADDS3
    addi a1, a1, -1
    bnez a1, 1b
    fmv.x.w t0, ft0
    sw t0, 0(a0)
    sw t1, 4(a0)
    sw t2, 8(a0)
    sw t3, 12(a0)
    ret

    FN v_fdiv_l1
    HINT 4
    add t1, t1, a4
    fdiv.s ft0, fa0, fa1
    add t2, t2, a5
    xor t3, t3, a4
    addi a1, a1, -1
    bnez a1, 1b
    fmv.x.w t0, ft0
    sw t0, 0(a0)
    sw t1, 4(a0)
    sw t2, 8(a0)
    sw t3, 12(a0)
    ret

    /* E. control: no divider, scalar and bundled */
    FN v_add_scalar
    addi t0, t0, 1
    ADDS3
    DONE

    FN v_add_l0
    HINT 4
    addi t0, t0, 1
    ADDS3
    DONE
