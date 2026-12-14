/*
 * loop_bench.S (plan 3.3): time the hot loops of fir and lms, hand-scheduled vs LLVM
 * baseline, outside the benchmark.
 *
 * Each loop body is the original bytes (frag_*.s, made by tools/extract_loop.py) at the
 * same offset within a 64 B I-cache line, so bundles and straddles are those of the
 * benchmark binary. A wrapper sets up the registers the loop reads, runs n iterations
 * (8 taps each) and returns. Arguments: a0 = x, a1 = y (float buffers), a2 = n.
 * Three latency probes (fma_chain, fma_indep, load_use) measure the FPU and load-to-use
 * latency the loops run into.
 */
    .macro PROLOGUE name
    .text
    .globl \name
    .type \name, @function
    .balign 4
\name:
    addi sp, sp, -112
    sw s0, 0(sp)
    sw s1, 4(sp)
    sw s2, 8(sp)
    sw s3, 12(sp)
    sw s4, 16(sp)
    sw s5, 20(sp)
    sw s6, 24(sp)
    sw s7, 28(sp)
    sw s8, 32(sp)
    sw s9, 36(sp)
    sw s10, 40(sp)
    sw s11, 44(sp)
    fsw fs0, 48(sp)
    fsw fs1, 52(sp)
    fsw fs2, 56(sp)
    fsw fs3, 60(sp)
    fsw fs4, 64(sp)
    fsw fs5, 68(sp)
    fsw fs6, 72(sp)
    fsw fs7, 76(sp)
    fsw fs8, 80(sp)
    fsw fs9, 84(sp)
    fsw fs10, 88(sp)
    fsw fs11, 92(sp)
    li t0, 0x3f000000           /* 0.5f */
    .endm
    .macro EPILOGUE
    lw s0, 0(sp)
    lw s1, 4(sp)
    lw s2, 8(sp)
    lw s3, 12(sp)
    lw s4, 16(sp)
    lw s5, 20(sp)
    lw s6, 24(sp)
    lw s7, 28(sp)
    lw s8, 32(sp)
    lw s9, 36(sp)
    lw s10, 40(sp)
    lw s11, 44(sp)
    flw fs0, 48(sp)
    flw fs1, 52(sp)
    flw fs2, 56(sp)
    flw fs3, 60(sp)
    flw fs4, 64(sp)
    flw fs5, 68(sp)
    flw fs6, 72(sp)
    flw fs7, 76(sp)
    flw fs8, 80(sp)
    flw fs9, 84(sp)
    flw fs10, 88(sp)
    flw fs11, 92(sp)
    addi sp, sp, 112
    ret
    .endm

/* lms filter loop, hand: a7 = x, a0 = y, t1 = 8n (step -8), fa4 = accumulator */
    PROLOGUE lms_hand_A
    mv a7, a0
    mv a0, a1
    slli t1, a2, 3
    fmv.w.x fa4, zero
    j lms_hand_A_loop
    .include "frag_lms_hand_A.s"
    EPILOGUE

/* lms update loop, hand: a6 = x, a0 = w (read/write), a7 = 8n (step -8), fs1 = mu*err */
    PROLOGUE lms_hand_B
    mv a6, a0
    mv a0, a1
    slli a7, a2, 3
    fmv.w.x fs1, t0
    j lms_hand_B_loop
    .include "frag_lms_hand_B.s"
    EPILOGUE

/* lms filter loop, LLVM: t2 = x, s0 = y, ends when t2 == a0, fa3 = accumulator */
    PROLOGUE lms_llvm_A
    mv t2, a0
    mv s0, a1
    slli t0, a2, 5
    add a0, t2, t0
    fmv.w.x fa3, zero
    j lms_llvm_A_loop
    .include "frag_lms_llvm_A.s"
    EPILOGUE

/* lms update loop, LLVM: s0 = x, s1 = w (read/write), ends when s0 == a0, fa3 = mu*err */
    PROLOGUE lms_llvm_B
    mv s0, a0
    mv s1, a1
    fmv.w.x fa3, t0
    slli t0, a2, 5
    add a0, s0, t0
    j lms_llvm_B_loop
    .include "frag_lms_llvm_B.s"
    EPILOGUE

/* fir inner loop, hand: a4 = x, a5 = y, a0 = 8n (step -8), fa6 = accumulator */
    PROLOGUE fir_hand
    mv a4, a0
    mv a5, a1
    slli a0, a2, 3
    fmv.w.x fa6, zero
    j fir_hand_loop
    .include "frag_fir_hand.s"
    EPILOGUE

/* fir inner loop, LLVM: a5 = x, t1 = y, ends when a5 == s2, fa4 = accumulator */
    PROLOGUE fir_llvm
    mv a5, a0
    mv t1, a1
    slli t0, a2, 5
    add s2, a5, t0
    fmv.w.x fa4, zero
    j fir_llvm_loop
    .include "frag_fir_llvm.s"
    EPILOGUE

/* latency probes, scalar, 8 operations per iteration */
    .option push
    .option norvc
    PROLOGUE fma_chain          /* 8 dependent fmadd.s: cycles/iter / 8 = FMA latency */
    fmv.w.x fa1, t0
    fmv.w.x fa2, t0
    fmv.w.x fa0, zero
    .balign 64
1:  fmadd.s fa0, fa1, fa2, fa0
    fmadd.s fa0, fa1, fa2, fa0
    fmadd.s fa0, fa1, fa2, fa0
    fmadd.s fa0, fa1, fa2, fa0
    fmadd.s fa0, fa1, fa2, fa0
    fmadd.s fa0, fa1, fa2, fa0
    fmadd.s fa0, fa1, fa2, fa0
    fmadd.s fa0, fa1, fa2, fa0
    addi a2, a2, -1
    bnez a2, 1b
    EPILOGUE

    PROLOGUE fma_indep          /* 8 independent fmadd.s: throughput */
    fmv.w.x fa1, t0
    fmv.w.x fa2, t0
    .balign 64
1:  fmadd.s ft0, fa1, fa2, fa1
    fmadd.s ft1, fa1, fa2, fa1
    fmadd.s ft2, fa1, fa2, fa1
    fmadd.s ft3, fa1, fa2, fa1
    fmadd.s ft4, fa1, fa2, fa1
    fmadd.s ft5, fa1, fa2, fa1
    fmadd.s ft6, fa1, fa2, fa1
    fmadd.s ft7, fa1, fa2, fa1
    addi a2, a2, -1
    bnez a2, 1b
    EPILOGUE

    PROLOGUE load_use           /* 8 x (flw; fmadd.s using it at once), independent pairs */
    fmv.w.x fa1, t0
    .balign 64
1:  flw ft0, 0(a0)
    fmadd.s ft8, ft0, fa1, fa1
    flw ft1, 4(a0)
    fmadd.s ft9, ft1, fa1, fa1
    flw ft2, 8(a0)
    fmadd.s ft10, ft2, fa1, fa1
    flw ft3, 12(a0)
    fmadd.s ft11, ft3, fa1, fa1
    flw ft4, 16(a0)
    fmadd.s ft8, ft4, fa1, fa1
    flw ft5, 20(a0)
    fmadd.s ft9, ft5, fa1, fa1
    flw ft6, 24(a0)
    fmadd.s ft10, ft6, fa1, fa1
    flw ft7, 28(a0)
    fmadd.s ft11, ft7, fa1, fa1
    addi a2, a2, -1
    bnez a2, 1b
    EPILOGUE
    PROLOGUE store8             /* 8 fsw of ready registers to consecutive words */
    fmv.w.x ft0, t0
    .balign 64
1:  fsw ft0, 0(a1)
    fsw ft0, 4(a1)
    fsw ft0, 8(a1)
    fsw ft0, 12(a1)
    fsw ft0, 16(a1)
    fsw ft0, 20(a1)
    fsw ft0, 24(a1)
    fsw ft0, 28(a1)
    addi a2, a2, -1
    bnez a2, 1b
    EPILOGUE

    PROLOGUE load8              /* 8 flw, results unused: control for store8 */
    .balign 64
1:  flw ft0, 0(a1)
    flw ft1, 4(a1)
    flw ft2, 8(a1)
    flw ft3, 12(a1)
    flw ft4, 16(a1)
    flw ft5, 20(a1)
    flw ft6, 24(a1)
    flw ft7, 28(a1)
    addi a2, a2, -1
    bnez a2, 1b
    EPILOGUE

    PROLOGUE store_load         /* 8 x (fsw; flw of another word) */
    fmv.w.x ft0, t0
    .balign 64
1:  fsw ft0, 0(a1)
    flw ft1, 0(a0)
    fsw ft0, 4(a1)
    flw ft2, 4(a0)
    fsw ft0, 8(a1)
    flw ft3, 8(a0)
    fsw ft0, 12(a1)
    flw ft4, 12(a0)
    fsw ft0, 16(a1)
    flw ft5, 16(a0)
    fsw ft0, 20(a1)
    flw ft6, 20(a0)
    fsw ft0, 24(a1)
    flw ft7, 24(a0)
    fsw ft0, 28(a1)
    flw ft8, 28(a0)
    addi a2, a2, -1
    bnez a2, 1b
    EPILOGUE

    PROLOGUE fma_store          /* 8 x (fmadd; fsw of its result at once) */
    fmv.w.x fa1, t0
    .balign 64
1:  fmadd.s ft0, fa1, fa1, fa1
    fsw ft0, 0(a1)
    fmadd.s ft1, fa1, fa1, fa1
    fsw ft1, 4(a1)
    fmadd.s ft2, fa1, fa1, fa1
    fsw ft2, 8(a1)
    fmadd.s ft3, fa1, fa1, fa1
    fsw ft3, 12(a1)
    fmadd.s ft4, fa1, fa1, fa1
    fsw ft4, 16(a1)
    fmadd.s ft5, fa1, fa1, fa1
    fsw ft5, 20(a1)
    fmadd.s ft6, fa1, fa1, fa1
    fsw ft6, 24(a1)
    fmadd.s ft7, fa1, fa1, fa1
    fsw ft7, 28(a1)
    addi a2, a2, -1
    bnez a2, 1b
    EPILOGUE
    .option pop
