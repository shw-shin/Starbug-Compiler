    /* lms_hand_B: lms_f32_taps256_n128_vliw_wally.elf 0x8000069c..0x8000072e, line offset 28 */
    .balign 64
    .fill 28, 1, 0
lms_hand_B_loop:
    .hword 0x2087, 0x0008   /* 8000069c: flw	ft1,0(a6) */
    .hword 0x6114           /* 800006a0: flw	fa3,0(a0) */
    .hword 0x4009           /* 800006a2: c.li	zero,2 */
    .hword 0x2187, 0x0045   /* 800006a4: flw	ft3,4(a0) */
    .hword 0xf243, 0x6890   /* 800006a8: fmadd.s	ft4,ft1,fs1,fa3 */
    .hword 0x2587, 0x0048   /* 800006ac: flw	fa1,4(a6) */
    .hword 0x400d           /* 800006b0: c.li	zero,3 */
    .hword 0x2107, 0x0085   /* 800006b2: flw	ft2,8(a0) */
    .hword 0x0813, 0x0208   /* 800006b6: addi	a6,a6,32 */
    .hword 0xf843, 0x1895   /* 800006ba: fmadd.s	fa6,fa1,fs1,ft3 */
    .hword 0x2887, 0xfe88   /* 800006be: flw	fa7,-24(a6) */
    .hword 0x2287, 0x00c5   /* 800006c2: flw	ft5,12(a0) */
    .hword 0x2307, 0x0105   /* 800006c6: flw	ft6,16(a0) */
    .hword 0x2387, 0x0145   /* 800006ca: flw	ft7,20(a0) */
    .hword 0x6d00           /* 800006ce: flw	fs0,24(a0) */
    .hword 0x2027, 0x0045   /* 800006d0: fsw	ft4,0(a0) */
    .hword 0x6d50           /* 800006d4: flw	fa2,28(a0) */
    .hword 0x4011           /* 800006d6: c.li	zero,4 */
    .hword 0x2907, 0xfec8   /* 800006d8: flw	fs2,-20(a6) */
    .hword 0x0513, 0x0205   /* 800006dc: addi	a0,a0,32 */
    .hword 0x18e1           /* 800006e0: addi	a7,a7,-8 */
    .hword 0xf743, 0x1098   /* 800006e2: fmadd.s	fa4,fa7,fs1,ft2 */
    .hword 0x2227, 0xff05   /* 800006e6: fsw	fa6,-28(a0) */
    .hword 0x79c3, 0x2899   /* 800006ea: fmadd.s	fs3,fs2,fs1,ft5 */
    .hword 0x2a07, 0xff08   /* 800006ee: flw	fs4,-16(a6) */
    .hword 0x2427, 0xfee5   /* 800006f2: fsw	fa4,-24(a0) */
    .hword 0x4009           /* 800006f6: c.li	zero,2 */
    .hword 0x2627, 0xff35   /* 800006f8: fsw	fs3,-20(a0) */
    .hword 0x7ac3, 0x309a   /* 800006fc: fmadd.s	fs5,fs4,fs1,ft6 */
    .hword 0x2b07, 0xff48   /* 80000700: flw	fs6,-12(a6) */
    .hword 0x4009           /* 80000704: c.li	zero,2 */
    .hword 0x2827, 0xff55   /* 80000706: fsw	fs5,-16(a0) */
    .hword 0x7bc3, 0x389b   /* 8000070a: fmadd.s	fs7,fs6,fs1,ft7 */
    .hword 0x2c07, 0xff88   /* 8000070e: flw	fs8,-8(a6) */
    .hword 0x4009           /* 80000712: c.li	zero,2 */
    .hword 0x2a27, 0xff75   /* 80000714: fsw	fs7,-12(a0) */
    .hword 0x7cc3, 0x409c   /* 80000718: fmadd.s	fs9,fs8,fs1,fs0 */
    .hword 0x2d07, 0xffc8   /* 8000071c: flw	fs10,-4(a6) */
    .hword 0x4009           /* 80000720: c.li	zero,2 */
    .hword 0x2c27, 0xff95   /* 80000722: fsw	fs9,-8(a0) */
    .hword 0x7dc3, 0x609d   /* 80000726: fmadd.s	fs11,fs10,fs1,fa2 */
    .hword 0x2e27, 0xffb5   /* 8000072a: fsw	fs11,-4(a0) */
    .hword 0x97e3, 0xf608   /* 8000072e: bnez	a7,8000069c <arm_lms_f32+0x2a4> */
lms_hand_B_exit:
