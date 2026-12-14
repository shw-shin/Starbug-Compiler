// div_probe: see div_probe.S. Checks the final state against a C model of
// in-order execution and measures cycles per iteration.
#include <stdint.h>
#include <stdio.h>
#include <string.h>

typedef void (*variant_fn)(uint32_t *st, uint32_t n);
#define V(x) void x(uint32_t *, uint32_t);
V(v_div_scalar) V(v_div_l0) V(v_div_l1) V(v_div_l3) V(v_div2_scalar) V(v_div2_l12)
V(v_mul3_scalar) V(v_mul3_l123) V(v_fdiv_scalar) V(v_fdiv_l1) V(v_add_scalar) V(v_add_l0)

enum Kind { DIV, DIV2, MUL3, FDIV, ADD };
static const struct {
  const char *name;
  variant_fn fn;
  enum Kind kind;
} kVariants[] = {
    {"div_scalar", v_div_scalar, DIV},   {"div_l0", v_div_l0, DIV},
    {"div_l1", v_div_l1, DIV},           {"div_l3", v_div_l3, DIV},
    {"div2_scalar", v_div2_scalar, DIV2}, {"div2_l12", v_div2_l12, DIV2},
    {"mul3_scalar", v_mul3_scalar, MUL3}, {"mul3_l123", v_mul3_l123, MUL3},
    {"fdiv_scalar", v_fdiv_scalar, FDIV}, {"fdiv_l1", v_fdiv_l1, FDIV},
    {"add_scalar", v_add_scalar, ADD},   {"add_l0", v_add_l0, ADD},
};

static const uint32_t kInit[10] = {0, 0x11, 0x2203, 0x30405,
                                   1000003u, 7u, (uint32_t)-123457, 0x1234567u,
                                   0x40400000u /* 3.0f */, 0x40e00000u /* 7.0f */};

static void model(uint32_t *s, uint32_t n, enum Kind k) {
  int32_t a2 = (int32_t)s[4], a3 = (int32_t)s[5], a4 = (int32_t)s[6], a5 = (int32_t)s[7];
  for (uint32_t i = 0; i < n; ++i) {
    switch (k) {
      case DIV:  s[0] = (uint32_t)(a2 / a3); s[1] += s[6]; s[2] += s[7]; s[3] ^= s[6]; break;
      case DIV2: s[1] += s[6]; s[0] = (uint32_t)(a2 / a3); s[2] = (uint32_t)(a4 % a3); s[3] ^= s[6]; break;
      case MUL3: s[1] += s[6]; s[0] = (uint32_t)a2 * (uint32_t)a3; s[2] = (uint32_t)a4 * (uint32_t)a5;
                 s[3] = (uint32_t)a3 * (uint32_t)a5; break;
      case FDIV: { float x, y, q; memcpy(&x, &s[8], 4); memcpy(&y, &s[9], 4); q = x / y;
                   memcpy(&s[0], &q, 4); s[1] += s[6]; s[2] += s[7]; s[3] ^= s[6]; break; }
      case ADD:  s[0] += 1; s[1] += s[6]; s[2] += s[7]; s[3] ^= s[6]; break;
    }
  }
}

static inline uint32_t rdcycle(void) {
  uint32_t c;
  __asm__ volatile("csrr %0, mcycle" : "=r"(c));
  return c;
}

static uint32_t run(variant_fn fn, uint32_t *st, uint32_t n) {
  memcpy(st, kInit, sizeof(kInit));
  uint32_t c0 = rdcycle();
  fn(st, n);
  uint32_t c1 = rdcycle();
  return c1 - c0;
}

int main(void) {
  enum { N1 = 8, N2 = 72 };
  unsigned failures = 0, total = sizeof(kVariants) / sizeof(kVariants[0]);
  printf("div probe: N1=%d N2=%d\n", N1, N2);
  for (unsigned v = 0; v < total; ++v) {
    uint32_t st[10], ref[10];
    run(kVariants[v].fn, st, 1);  // warm the I-cache
    uint32_t c1 = run(kVariants[v].fn, st, N1);
    uint32_t c2 = run(kVariants[v].fn, st, N2);
    memcpy(ref, kInit, sizeof(kInit));
    model(ref, N2, kVariants[v].kind);
    int pass = 1;
    for (int k = 0; k < 4; ++k) pass &= (st[k] == ref[k]);
    failures += (unsigned)!pass;
    printf("%-12s cycles(N1)=%lu cycles(N2)=%lu per_iter_x100=%lu %s\n", kVariants[v].name,
           (unsigned long)c1, (unsigned long)c2,
           (unsigned long)((c2 - c1) * 100u / (N2 - N1)), pass ? "PASS" : "FAIL");
    if (!pass)
      for (int k = 0; k < 4; ++k)
        printf("  st[%d] got=%08lx expected=%08lx\n", k, (unsigned long)st[k],
               (unsigned long)ref[k]);
  }
  printf("summary: %u/%u failed\n", failures, total);
  return (int)failures;
}
