    /* fir_hand: fir_f32_taps256_n128_vliw_wally.elf 0x800004a6..0x8000051c, line offset 38 */
    .balign 64
    .fill 38, 1, 0
fir_hand_loop:
    .hword 0x2887, 0x0007   /* 800004a6: flw	fa7,0(a4) */
    .hword 0xa907, 0x0007   /* 800004aa: flw	fs2,0(a5) */
    .hword 0x2987, 0x0047   /* 800004ae: flw	fs3,4(a4) */
    .hword 0x4009           /* 800004b2: c.li	zero,2 */
    .hword 0x63d0           /* 800004b4: flw	fa2,4(a5) */
    .hword 0xfa43, 0x8128   /* 800004b6: fmadd.s	fs4,fa7,fs2,fa6 */
    .hword 0x4009           /* 800004ba: c.li	zero,2 */
    .hword 0x2a87, 0x0087   /* 800004bc: flw	fs5,8(a4) */
    .hword 0xfcc3, 0xa0c9   /* 800004c0: fmadd.s	fs9,fs3,fa2,fs4 */
    .hword 0xab07, 0x0087   /* 800004c4: flw	fs6,8(a5) */
    .hword 0x4009           /* 800004c8: c.li	zero,2 */
    .hword 0x2b87, 0x00c7   /* 800004ca: flw	fs7,12(a4) */
    .hword 0xff43, 0xc96a   /* 800004ce: fmadd.s	ft10,fs5,fs6,fs9 */
    .hword 0xac07, 0x00c7   /* 800004d2: flw	fs8,12(a5) */
    .hword 0x4009           /* 800004d6: c.li	zero,2 */
    .hword 0x2d07, 0x0107   /* 800004d8: flw	fs10,16(a4) */
    .hword 0xf6c3, 0xf18b   /* 800004dc: fmadd.s	fa3,fs7,fs8,ft10 */
    .hword 0xad87, 0x0107   /* 800004e0: flw	fs11,16(a5) */
    .hword 0x4009           /* 800004e4: c.li	zero,2 */
    .hword 0x2e07, 0x0147   /* 800004e6: flw	ft8,20(a4) */
    .hword 0x70c3, 0x69bd   /* 800004ea: fmadd.s	ft1,fs10,fs11,fa3 */
    .hword 0xae87, 0x0147   /* 800004ee: flw	ft9,20(a5) */
    .hword 0x400d           /* 800004f2: c.li	zero,3 */
    .hword 0x2f87, 0x0187   /* 800004f4: flw	ft11,24(a4) */
    .hword 0x1561           /* 800004f8: addi	a0,a0,-8 */
    .hword 0x7143, 0x09de   /* 800004fa: fmadd.s	ft2,ft8,ft9,ft1 */
    .hword 0x6f98           /* 800004fe: flw	fa4,24(a5) */
    .hword 0x4009           /* 80000500: c.li	zero,2 */
    .hword 0x6f5c           /* 80000502: flw	fa5,28(a4) */
    .hword 0xf1c3, 0x10ef   /* 80000504: fmadd.s	ft3,ft11,fa4,ft2 */
    .hword 0x4009           /* 80000508: c.li	zero,2 */
    .hword 0xa007, 0x01c7   /* 8000050a: flw	ft0,28(a5) */
    .hword 0x0713, 0x0207   /* 8000050e: addi	a4,a4,32 */
    .hword 0x4009           /* 80000512: c.li	zero,2 */
    .hword 0x8793, 0x0207   /* 80000514: addi	a5,a5,32 */
    .hword 0xf843, 0x1807   /* 80000518: fmadd.s	fa6,fa5,ft0,ft3 */
    .hword 0xf549           /* 8000051c: bnez	a0,800004a6 <arm_fir_f32+0x10a> */
fir_hand_exit:
