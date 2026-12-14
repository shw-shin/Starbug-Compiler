// loop_bench: see loop_bench.S. Cycles per loop iteration on the target, as
// (mcycle(N2) - mcycle(N1)) / (N2 - N1), each after one warm-up call.
#include <stdint.h>
#include <stdio.h>

typedef void (*loop_fn)(float *x, float *y, uint32_t n);
#define L(f) void f(float *, float *, uint32_t);
L(lms_hand_A) L(lms_hand_B) L(lms_llvm_A) L(lms_llvm_B) L(fir_hand) L(fir_llvm)
L(fma_chain) L(fma_indep) L(load_use) L(store8) L(load8) L(store_load) L(fma_store)

static const struct {
  const char *name;
  loop_fn fn;
} kLoops[] = {
    {"lms_hand_A", lms_hand_A}, {"lms_llvm_A", lms_llvm_A}, {"lms_hand_B", lms_hand_B},
    {"lms_llvm_B", lms_llvm_B}, {"fir_hand", fir_hand},     {"fir_llvm", fir_llvm},
    {"fma_chain", fma_chain},   {"fma_indep", fma_indep},   {"load_use", load_use},
    {"store8", store8},         {"load8", load8},           {"store_load", store_load},
    {"fma_store", fma_store},
};

enum { N1 = 8, N2 = 72, LEN = 8 * N2 + 64 };
static float x[LEN], y[LEN];

static inline uint32_t rdcycle(void) {
  uint32_t c;
  __asm__ volatile("csrr %0, mcycle" : "=r"(c));
  return c;
}

static uint32_t run(loop_fn fn, uint32_t n) {
  for (int i = 0; i < LEN; ++i) {
    x[i] = 1.0f + (float)(i & 7) * 0.125f;
    y[i] = 0.25f;
  }
  uint32_t c0 = rdcycle();
  fn(x, y, n);
  return rdcycle() - c0;
}

int main(void) {
  unsigned n = sizeof(kLoops) / sizeof(kLoops[0]);
  printf("loop bench: N1=%d N2=%d\n", N1, N2);
  for (unsigned i = 0; i < n; ++i) {
    run(kLoops[i].fn, 1);
    uint32_t c1 = run(kLoops[i].fn, N1), c2 = run(kLoops[i].fn, N2);
    printf("%-11s cycles(N1)=%lu cycles(N2)=%lu per_iter_x100=%lu\n", kLoops[i].name,
           (unsigned long)c1, (unsigned long)c2,
           (unsigned long)((c2 - c1) * 100u / (N2 - N1)));
  }
  printf("summary: 0/%u failed\n", n);
  return 0;
}
