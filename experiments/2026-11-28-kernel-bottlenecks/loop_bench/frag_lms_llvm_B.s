    /* lms_llvm_B: lms_f32_taps256_n128_starbug.elf 0x800015d0..0x8000163c, line offset 16 */
    .balign 64
    .fill 16, 1, 0
lms_llvm_B_loop:
    .hword 0x6010           /* 800015d0: flw	fa2,0(s0) */
    .hword 0x608c           /* 800015d2: flw	fa1,0(s1) */
    .hword 0x4009           /* 800015d4: c.li	zero,2 */
    .hword 0x60c8           /* 800015d6: flw	fa0,4(s1) */
    .hword 0xf643, 0x58c6   /* 800015d8: fmadd.s	fa2,fa3,fa2,fa1 */
    .hword 0xa007, 0x0084   /* 800015dc: flw	ft0,8(s1) */
    .hword 0xa087, 0x00c4   /* 800015e0: flw	ft1,12(s1) */
    .hword 0xe090           /* 800015e4: fsw	fa2,0(s1) */
    .hword 0x6050           /* 800015e6: flw	fa2,4(s0) */
    .hword 0x4009           /* 800015e8: c.li	zero,2 */
    .hword 0x688c           /* 800015ea: flw	fa1,16(s1) */
    .hword 0xf643, 0x50c6   /* 800015ec: fmadd.s	fa2,fa3,fa2,fa0 */
    .hword 0xe0d0           /* 800015f0: fsw	fa2,4(s1) */
    .hword 0x6410           /* 800015f2: flw	fa2,8(s0) */
    .hword 0x4009           /* 800015f4: c.li	zero,2 */
    .hword 0x68c8           /* 800015f6: flw	fa0,20(s1) */
    .hword 0xf643, 0x00c6   /* 800015f8: fmadd.s	fa2,fa3,fa2,ft0 */
    .hword 0xe490           /* 800015fc: fsw	fa2,8(s1) */
    .hword 0x6450           /* 800015fe: flw	fa2,12(s0) */
    .hword 0x4009           /* 80001600: c.li	zero,2 */
    .hword 0xa007, 0x0184   /* 80001602: flw	ft0,24(s1) */
    .hword 0xf643, 0x08c6   /* 80001606: fmadd.s	fa2,fa3,fa2,ft1 */
    .hword 0xe4d0           /* 8000160a: fsw	fa2,12(s1) */
    .hword 0x6810           /* 8000160c: flw	fa2,16(s0) */
    .hword 0x4009           /* 8000160e: c.li	zero,2 */
    .hword 0xa087, 0x01c4   /* 80001610: flw	ft1,28(s1) */
    .hword 0xf643, 0x58c6   /* 80001614: fmadd.s	fa2,fa3,fa2,fa1 */
    .hword 0xe890           /* 80001618: fsw	fa2,16(s1) */
    .hword 0x6850           /* 8000161a: flw	fa2,20(s0) */
    .hword 0xf643, 0x50c6   /* 8000161c: fmadd.s	fa2,fa3,fa2,fa0 */
    .hword 0xe8d0           /* 80001620: fsw	fa2,20(s1) */
    .hword 0x6c10           /* 80001622: flw	fa2,24(s0) */
    .hword 0xf643, 0x00c6   /* 80001624: fmadd.s	fa2,fa3,fa2,ft0 */
    .hword 0xec90           /* 80001628: fsw	fa2,24(s1) */
    .hword 0x6c50           /* 8000162a: flw	fa2,28(s0) */
    .hword 0x4009           /* 8000162c: c.li	zero,2 */
    .hword 0x0413, 0x0204   /* 8000162e: addi	s0,s0,32 */
    .hword 0xf643, 0x08c6   /* 80001632: fmadd.s	fa2,fa3,fa2,ft1 */
    .hword 0xecd0           /* 80001636: fsw	fa2,28(s1) */
    .hword 0x8493, 0x0204   /* 80001638: addi	s1,s1,32 */
    .hword 0x1ae3, 0xf8a4   /* 8000163c: bne	s0,a0,800015d0 <arm_lms_f32+0x310> */
lms_llvm_B_exit:
