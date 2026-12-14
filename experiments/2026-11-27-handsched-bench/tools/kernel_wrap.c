// kernel_wrap.c: measure a benchmark kernel without editing the benchmark sources.
// Linked with -Wl,--wrap=<kernel>; every call from the driver goes through
// __wrap_<kernel>, which reads mcycle/minstret around __real_<kernel> and prints
//   KWRAP <kernel> call=<k> cycles=<c> instret=<i> sum_cycles=<s> checksum=<x>
// for the first call and every 32nd call. The checksum (FNV-1a over the output
// buffer) lets scalar and VLIW builds be compared even when the driver prints nothing.
// Select the kernel with -DKW_DP, -DKW_FIR or -DKW_FFT.
// -DKW_WARM: on the first call, run the kernel once unmeasured first (warm I-cache);
// the kernels overwrite their output, so results do not change.
#include <stdint.h>
#include <stdio.h>

static inline uint32_t rd_mcycle(void) {
  uint32_t v;
  __asm__ volatile("csrr %0, mcycle" : "=r"(v));
  return v;
}
static inline uint32_t rd_minstret(void) {
  uint32_t v;
  __asm__ volatile("csrr %0, minstret" : "=r"(v));
  return v;
}

static uint32_t fnv1a(const int32_t *p, uint32_t n) {
  uint32_t h = 2166136261u;
  for (uint32_t i = 0; i < n; ++i) {
    uint32_t w = (uint32_t)p[i];
    for (int b = 0; b < 4; ++b) {
      h ^= (w >> (8 * b)) & 0xffu;
      h *= 16777619u;
    }
  }
  return h;
}

static uint32_t kw_calls;
static uint64_t kw_sum;

static void kw_report(const char *name, uint32_t cyc, uint32_t ins, const int32_t *out, uint32_t n) {
  ++kw_calls;
  kw_sum += cyc;
  if (kw_calls == 1 || (kw_calls % 32) == 0)
    printf("KWRAP %s call=%lu cycles=%lu instret=%lu sum_cycles=%lu checksum=%08lx\n", name,
           (unsigned long)kw_calls, (unsigned long)cyc, (unsigned long)ins,
           (unsigned long)kw_sum, (unsigned long)fnv1a(out, n));
}

#ifdef KW_WARM
#define KW_WARMUP(call) do { if (kw_calls == 0) call; } while (0)
#else
#define KW_WARMUP(call) do { } while (0)
#endif

#if defined(KW_DP)
void __real_dot_product(const int32_t *, const int32_t *, int32_t *, uint64_t);
void __wrap_dot_product(const int32_t *a, const int32_t *b, int32_t *out, uint64_t len) {
  KW_WARMUP(__real_dot_product(a, b, out, len));
  uint32_t c0 = rd_mcycle(), i0 = rd_minstret();
  __real_dot_product(a, b, out, len);
  uint32_t c1 = rd_mcycle(), i1 = rd_minstret();
  kw_report("dot_product", c1 - c0, i1 - i0, out, (uint32_t)len);
}
#elif defined(KW_FIR)
void __real_fir_filter(const int32_t *, const int32_t *, int32_t *, uint64_t, uint64_t);
void __wrap_fir_filter(const int32_t *in, const int32_t *co, int32_t *out, uint64_t ns, uint64_t nt) {
  KW_WARMUP(__real_fir_filter(in, co, out, ns, nt));
  uint32_t c0 = rd_mcycle(), i0 = rd_minstret();
  __real_fir_filter(in, co, out, ns, nt);
  uint32_t c1 = rd_mcycle(), i1 = rd_minstret();
  kw_report("fir_filter", c1 - c0, i1 - i0, out, (uint32_t)ns);
}
#elif defined(KW_FFT)
void __real_fft(const int32_t *, int32_t *, uint64_t);
void __wrap_fft(const int32_t *in, int32_t *out, uint64_t n) {
  KW_WARMUP(__real_fft(in, out, n));
  uint32_t c0 = rd_mcycle(), i0 = rd_minstret();
  __real_fft(in, out, n);
  uint32_t c1 = rd_mcycle(), i1 = rd_minstret();
  kw_report("fft", c1 - c0, i1 - i0, out, 2u * (uint32_t)n);
}
#else
#error "define KW_DP, KW_FIR or KW_FFT"
#endif
