    /* fir_llvm: fir_f32_taps256_n128_starbug.elf 0x800013b8..0x80001424, line offset 56 */
    .balign 64
    .fill 56, 1, 0
fir_llvm_loop:
    .hword 0x6394           /* 800013b8: flw	fa3,0(a5) */
    .hword 0x63d0           /* 800013ba: flw	fa2,4(a5) */
    .hword 0x678c           /* 800013bc: flw	fa1,8(a5) */
    .hword 0x67c8           /* 800013be: flw	fa0,12(a5) */
    .hword 0x2007, 0x0003   /* 800013c0: flw	ft0,0(t1) */
    .hword 0x4009           /* 800013c4: c.li	zero,2 */
    .hword 0x2087, 0x0043   /* 800013c6: flw	ft1,4(t1) */
    .hword 0x7743, 0x70d0   /* 800013ca: fmadd.s	fa4,ft0,fa3,fa4 */
    .hword 0x4009           /* 800013ce: c.li	zero,2 */
    .hword 0x2107, 0x0083   /* 800013d0: flw	ft2,8(t1) */
    .hword 0xf743, 0x70c0   /* 800013d4: fmadd.s	fa4,ft1,fa2,fa4 */
    .hword 0x4009           /* 800013d8: c.li	zero,2 */
    .hword 0x2187, 0x00c3   /* 800013da: flw	ft3,12(t1) */
    .hword 0x7743, 0x70b1   /* 800013de: fmadd.s	fa4,ft2,fa1,fa4 */
    .hword 0x4009           /* 800013e2: c.li	zero,2 */
    .hword 0x6b94           /* 800013e4: flw	fa3,16(a5) */
    .hword 0xf743, 0x70a1   /* 800013e6: fmadd.s	fa4,ft3,fa0,fa4 */
    .hword 0x6bd0           /* 800013ea: flw	fa2,20(a5) */
    .hword 0xa007, 0x0187   /* 800013ec: flw	ft0,24(a5) */
    .hword 0xa087, 0x01c7   /* 800013f0: flw	ft1,28(a5) */
    .hword 0x4009           /* 800013f4: c.li	zero,2 */
    .hword 0x2587, 0x0103   /* 800013f6: flw	fa1,16(t1) */
    .hword 0x8793, 0x0207   /* 800013fa: addi	a5,a5,32 */
    .hword 0x4009           /* 800013fe: c.li	zero,2 */
    .hword 0x2107, 0x0183   /* 80001400: flw	ft2,24(t1) */
    .hword 0xf743, 0x70d5   /* 80001404: fmadd.s	fa4,fa1,fa3,fa4 */
    .hword 0x2507, 0x0143   /* 80001408: flw	fa0,20(t1) */
    .hword 0x4009           /* 8000140c: c.li	zero,2 */
    .hword 0x2187, 0x01c3   /* 8000140e: flw	ft3,28(t1) */
    .hword 0x7743, 0x70c5   /* 80001412: fmadd.s	fa4,fa0,fa2,fa4 */
    .hword 0x4009           /* 80001416: c.li	zero,2 */
    .hword 0x0313, 0x0203   /* 80001418: addi	t1,t1,32 */
    .hword 0x7743, 0x7001   /* 8000141c: fmadd.s	fa4,ft2,ft0,fa4 */
    .hword 0xf743, 0x7011   /* 80001420: fmadd.s	fa4,ft3,ft1,fa4 */
    .hword 0x9ae3, 0xf927   /* 80001424: bne	a5,s2,800013b8 <arm_fir_f32+0x178> */
fir_llvm_exit:
