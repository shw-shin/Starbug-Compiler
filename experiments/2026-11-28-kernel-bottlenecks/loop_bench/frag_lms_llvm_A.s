    /* lms_llvm_A: lms_f32_taps256_n128_starbug.elf 0x80001448..0x800014bc, line offset 8 */
    .balign 64
    .fill 8, 1, 0
lms_llvm_A_loop:
    .hword 0xa607, 0x0003   /* 80001448: flw	fa2,0(t2) */
    .hword 0xa587, 0x0043   /* 8000144c: flw	fa1,4(t2) */
    .hword 0xa507, 0x0083   /* 80001450: flw	fa0,8(t2) */
    .hword 0xa007, 0x00c3   /* 80001454: flw	ft0,12(t2) */
    .hword 0x2087, 0x0004   /* 80001458: flw	ft1,0(s0) */
    .hword 0x4009           /* 8000145c: c.li	zero,2 */
    .hword 0x2107, 0x0044   /* 8000145e: flw	ft2,4(s0) */
    .hword 0xf6c3, 0x68c0   /* 80001462: fmadd.s	fa3,ft1,fa2,fa3 */
    .hword 0x4009           /* 80001466: c.li	zero,2 */
    .hword 0x2187, 0x0084   /* 80001468: flw	ft3,8(s0) */
    .hword 0x76c3, 0x68b1   /* 8000146c: fmadd.s	fa3,ft2,fa1,fa3 */
    .hword 0x4009           /* 80001470: c.li	zero,2 */
    .hword 0x2207, 0x00c4   /* 80001472: flw	ft4,12(s0) */
    .hword 0xf6c3, 0x68a1   /* 80001476: fmadd.s	fa3,ft3,fa0,fa3 */
    .hword 0xa607, 0x0103   /* 8000147a: flw	fa2,16(t2) */
    .hword 0x76c3, 0x6802   /* 8000147e: fmadd.s	fa3,ft4,ft0,fa3 */
    .hword 0xa587, 0x0143   /* 80001482: flw	fa1,20(t2) */
    .hword 0xa087, 0x0183   /* 80001486: flw	ft1,24(t2) */
    .hword 0xa107, 0x01c3   /* 8000148a: flw	ft2,28(t2) */
    .hword 0x4009           /* 8000148e: c.li	zero,2 */
    .hword 0x6808           /* 80001490: flw	fa0,16(s0) */
    .hword 0x8393, 0x0203   /* 80001492: addi	t2,t2,32 */
    .hword 0x4009           /* 80001496: c.li	zero,2 */
    .hword 0x2187, 0x0184   /* 80001498: flw	ft3,24(s0) */
    .hword 0x76c3, 0x68c5   /* 8000149c: fmadd.s	fa3,fa0,fa2,fa3 */
    .hword 0x2007, 0x0144   /* 800014a0: flw	ft0,20(s0) */
    .hword 0x4009           /* 800014a4: c.li	zero,2 */
    .hword 0x2207, 0x01c4   /* 800014a6: flw	ft4,28(s0) */
    .hword 0x76c3, 0x68b0   /* 800014aa: fmadd.s	fa3,ft0,fa1,fa3 */
    .hword 0x4009           /* 800014ae: c.li	zero,2 */
    .hword 0x0413, 0x0204   /* 800014b0: addi	s0,s0,32 */
    .hword 0xf6c3, 0x6811   /* 800014b4: fmadd.s	fa3,ft3,ft1,fa3 */
    .hword 0x76c3, 0x6822   /* 800014b8: fmadd.s	fa3,ft4,ft2,fa3 */
    .hword 0x96e3, 0xf8a3   /* 800014bc: bne	t2,a0,80001448 <arm_lms_f32+0x188> */
lms_llvm_A_exit:
