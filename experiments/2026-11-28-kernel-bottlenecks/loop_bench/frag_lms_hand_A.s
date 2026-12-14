    /* lms_hand_A: lms_f32_taps256_n128_vliw_wally.elf 0x8000050a..0x80000584, line offset 10 */
    .balign 64
    .fill 10, 1, 0
lms_hand_A_loop:
    .hword 0xa907, 0x0008   /* 8000050a: flw	fs2,0(a7) */
    .hword 0x2987, 0x0005   /* 8000050e: flw	fs3,0(a0) */
    .hword 0xaa07, 0x0048   /* 80000512: flw	fs4,4(a7) */
    .hword 0x400d           /* 80000516: c.li	zero,3 */
    .hword 0x2a87, 0x0045   /* 80000518: flw	fs5,4(a0) */
    .hword 0x1361           /* 8000051c: addi	t1,t1,-8 */
    .hword 0x7b43, 0x7139   /* 8000051e: fmadd.s	fs6,fs2,fs3,fa4 */
    .hword 0x4009           /* 80000522: c.li	zero,2 */
    .hword 0xab87, 0x0088   /* 80000524: flw	fs7,8(a7) */
    .hword 0x7dc3, 0xb15a   /* 80000528: fmadd.s	fs11,fs4,fs5,fs6 */
    .hword 0x2c07, 0x0085   /* 8000052c: flw	fs8,8(a0) */
    .hword 0x4009           /* 80000530: c.li	zero,2 */
    .hword 0xac87, 0x00c8   /* 80000532: flw	fs9,12(a7) */
    .hword 0xf043, 0xd98b   /* 80000536: fmadd.s	ft0,fs7,fs8,fs11 */
    .hword 0x2d07, 0x00c5   /* 8000053a: flw	fs10,12(a0) */
    .hword 0x4009           /* 8000053e: c.li	zero,2 */
    .hword 0xae07, 0x0108   /* 80000540: flw	ft8,16(a7) */
    .hword 0xf6c3, 0x01ac   /* 80000544: fmadd.s	fa3,fs9,fs10,ft0 */
    .hword 0x2e87, 0x0105   /* 80000548: flw	ft9,16(a0) */
    .hword 0x4009           /* 8000054c: c.li	zero,2 */
    .hword 0xaf07, 0x0148   /* 8000054e: flw	ft10,20(a7) */
    .hword 0x7243, 0x69de   /* 80000552: fmadd.s	ft4,ft8,ft9,fa3 */
    .hword 0x2f87, 0x0145   /* 80000556: flw	ft11,20(a0) */
    .hword 0x4009           /* 8000055a: c.li	zero,2 */
    .hword 0xa787, 0x0188   /* 8000055c: flw	fa5,24(a7) */
    .hword 0x72c3, 0x21ff   /* 80000560: fmadd.s	ft5,ft10,ft11,ft4 */
    .hword 0x2087, 0x0185   /* 80000564: flw	ft1,24(a0) */
    .hword 0x4009           /* 80000568: c.li	zero,2 */
    .hword 0xa107, 0x01c8   /* 8000056a: flw	ft2,28(a7) */
    .hword 0xf343, 0x2817   /* 8000056e: fmadd.s	ft6,fa5,ft1,ft5 */
    .hword 0x2187, 0x01c5   /* 80000572: flw	ft3,28(a0) */
    .hword 0x400d           /* 80000576: c.li	zero,3 */
    .hword 0x7743, 0x3031   /* 80000578: fmadd.s	fa4,ft2,ft3,ft6 */
    .hword 0x8893, 0x0208   /* 8000057c: addi	a7,a7,32 */
    .hword 0x0513, 0x0205   /* 80000580: addi	a0,a0,32 */
    .hword 0x13e3, 0xf803   /* 80000584: bnez	t1,8000050a <arm_lms_f32+0x112> */
lms_hand_A_exit:
