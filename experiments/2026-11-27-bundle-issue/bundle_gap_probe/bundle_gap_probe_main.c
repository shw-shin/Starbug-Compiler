// bundle_gap_probe: see bundle_gap_probe.S.
// For every variant: check the final state against a C model of in-order execution,
// and measure cycles per loop iteration as (mcycle(N2) - mcycle(N1)) / (N2 - N1).
#include <stdint.h>
#include <stdio.h>

typedef void (*variant_fn)(uint32_t *st, uint32_t n);

void v_back_to_back(uint32_t *, uint32_t);
void v_nop_between(uint32_t *, uint32_t);
void v_cnop_between(uint32_t *, uint32_t);
void v_scalar(uint32_t *, uint32_t);
void v_back_to_back_store(uint32_t *, uint32_t);
void v_scalar_store(uint32_t *, uint32_t);

static const struct {
  const char *name;
  variant_fn fn;
  int store;
} kVariants[] = {
    {"back_to_back", v_back_to_back, 0},
    {"nop_between", v_nop_between, 0},
    {"cnop_between", v_cnop_between, 0},
    {"scalar", v_scalar, 0},
    {"back_to_back_store", v_back_to_back_store, 1},
    {"scalar_store", v_scalar_store, 1},
};

static const uint32_t kInit[8] = {0x11, 0x2203, 0x30405, 0x4000607,
                                  0x5a5a0001, 0x00c3f00d, 0x13579bdf, 0x2468ace1};

static void model(uint32_t *s, uint32_t n, int store) {
  // s[0..3] = t0..t3, s[4..7] = a2..a5, s[8] = store target
  for (uint32_t i = 0; i < n; ++i) {
    s[0] += s[4];
    s[1] += s[5];
    s[2] ^= s[6];
    s[3] += s[7];
    if (store) s[8] = s[3]; else s[4] += s[1];
    s[5] += s[2];
    s[6] += s[3];
    s[7] += s[0];
  }
}

static inline uint32_t rdcycle(void) {
  uint32_t c;
  __asm__ volatile("csrr %0, mcycle" : "=r"(c));
  return c;
}

static uint32_t run(variant_fn fn, uint32_t *st, uint32_t n) {
  for (int k = 0; k < 8; ++k) st[k] = kInit[k];
  st[8] = 0;
  uint32_t c0 = rdcycle();
  fn(st, n);
  uint32_t c1 = rdcycle();
  return c1 - c0;
}

int main(void) {
  enum { N1 = 8, N2 = 72 };
  unsigned failures = 0;
  unsigned total = sizeof(kVariants) / sizeof(kVariants[0]);
  printf("bundle gap probe: N1=%d N2=%d\n", N1, N2);
  for (unsigned v = 0; v < total; ++v) {
    uint32_t st[9], ref[9];
    run(kVariants[v].fn, st, 1);  // warm the I-cache
    uint32_t c1 = run(kVariants[v].fn, st, N1);
    uint32_t c2 = run(kVariants[v].fn, st, N2);
    for (int k = 0; k < 8; ++k) ref[k] = kInit[k];
    ref[8] = 0;
    model(ref, N2, kVariants[v].store);
    int pass = 1;
    for (int k = 0; k < 9; ++k) pass &= (st[k] == ref[k]);
    failures += (unsigned)!pass;
    uint32_t d = c2 - c1;
    printf("%-20s cycles(N1)=%lu cycles(N2)=%lu per_iter_x100=%lu %s\n", kVariants[v].name,
           (unsigned long)c1, (unsigned long)c2, (unsigned long)(d * 100u / (N2 - N1)),
           pass ? "PASS" : "FAIL");
    if (!pass)
      for (int k = 0; k < 9; ++k)
        printf("  st[%d] got=%08lx expected=%08lx\n", k, (unsigned long)st[k], (unsigned long)ref[k]);
  }
  printf("summary: %u/%u failed\n", failures, total);
  return (int)failures;
}
