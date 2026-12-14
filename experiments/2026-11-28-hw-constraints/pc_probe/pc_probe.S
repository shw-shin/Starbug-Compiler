/*
 * pc_probe.S (plan 3.4): what PC do PC-reading and control-flow instructions see
 * inside a Starbug bundle, and what happens to the other members?
 *
 * Every probe has the signature  void p_x(uint32_t out[6])  and stores
 *   out[0] = t0  (auipc result, or ra after a jal)
 *   out[1] = t1  (7 if the lane-1/companion member "addi t1, x0, 7" executed)
 *   out[2] = t2  (address of the probed instruction, from la)
 *   out[3] = t3  (sled count: how many 2-byte "c.addi t3, 1" before the target ran)
 *   out[4] = t4  (1 if the jump/branch target instruction ran)
 *   out[5] = t5  (1 if the instruction right after the bundle ran = fall-through)
 * The C harness prints them; Spike (hint = NOP, sequential) gives the reference.
 *
 * Each bundle starts at a 64-byte boundary, so none crosses an I-cache line.
 * Code is assembled with norvc (sizes fixed); hints and the sled are raw 16-bit.
 * Lanes are assigned by position: the instruction right after the hint is lane 0.
 */
    .option norvc

    .macro HINT n
    .hword 0x4001 | (\n << 2)      /* c.li x0, n */
    .endm
    .macro SLED4                    /* four "c.addi t3, 1" (0x0e05), 8 bytes */
    .hword 0x0e05, 0x0e05, 0x0e05, 0x0e05
    .endm
    .macro ALIGN64                  /* rvc only for the padding: a 2-byte remainder needs c.nop */
    .option push
    .option rvc
    .balign 64
    .option pop
    .endm
    .macro FN name
    .text
    .globl \name
    .type \name, @function
    ALIGN64
\name:
    mv t6, ra
    li t0, 0
    li t1, 0
    li t3, 0
    li t4, 0
    li t5, 0
    .endm
    .macro DONE probe
    la t2, \probe
    sw t0, 0(a0)
    sw t1, 4(a0)
    sw t2, 8(a0)
    sw t3, 12(a0)
    sw t4, 16(a0)
    sw t5, 20(a0)
    mv ra, t6
    ret
    .endm

    /* 1. auipc in lane 0 */
    FN p_auipc_l0
    j 1f
    ALIGN64
1:  HINT 2
2:  auipc t0, 0
    addi t1, x0, 7
    DONE 2b

    /* 2. auipc in lane 1 (illegal by the contract: worker lanes see the bundle PC) */
    FN p_auipc_l1
    j 1f
    ALIGN64
1:  HINT 2
    addi t1, x0, 7
2:  auipc t0, 0
    DONE 2b

    /* 3. auipc in lane 3 */
    FN p_auipc_l3
    j 1f
    ALIGN64
1:  HINT 4
    addi t1, x0, 7
    addi t4, x0, 1
    addi t5, x0, 1
2:  auipc t0, 0
    DONE 2b

    /* 4. jal in lane 0 with a lane-1 member after it (sequentially skipped) */
    FN p_jal_l0
    j 1f
    ALIGN64
1:  HINT 2
2:  jal ra, 4f
    addi t1, x0, 7
    addi t5, x0, 1
    SLED4
4:  addi t4, x0, 1
    mv t0, ra
    DONE 2b

    /* 5. taken beq in lane 0 with a lane-1 member after it */
    FN p_beq_taken_l0
    j 1f
    ALIGN64
1:  HINT 2
2:  beq x0, x0, 4f
    addi t1, x0, 7
    addi t5, x0, 1
    SLED4
4:  addi t4, x0, 1
    DONE 2b

    /* 6. not-taken bne in lane 0 */
    FN p_bne_nottaken_l0
    j 1f
    ALIGN64
1:  HINT 2
2:  bne x0, x0, 4f
    addi t1, x0, 7
    addi t5, x0, 1
    SLED4
4:  addi t4, x0, 1
    DONE 2b

    /* 7. jal in lane 1 (illegal by the contract: worker-lane branch path disconnected) */
    FN p_jal_l1
    j 1f
    ALIGN64
1:  HINT 2
    addi t1, x0, 7
2:  jal ra, 4f
    addi t5, x0, 1
    SLED4
4:  addi t4, x0, 1
    mv t0, ra
    DONE 2b

    /* 8. taken beq in lane 1 (illegal by the contract) */
    FN p_beq_taken_l1
    j 1f
    ALIGN64
1:  HINT 2
    addi t1, x0, 7
2:  beq x0, x0, 4f
    addi t5, x0, 1
    SLED4
4:  addi t4, x0, 1
    DONE 2b

    /* 9. control: auipc with no hint (scalar) */
    FN p_auipc_scalar
    j 1f
    ALIGN64
1:
2:  auipc t0, 0
    addi t1, x0, 7
    DONE 2b
