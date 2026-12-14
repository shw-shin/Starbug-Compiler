/* alias_test (plan 4.2, candidate 2): loops whose pointers may overlap, compiled with
 * the Starbug flags under test, against reference loops compiled with optnone (strict
 * sequential order). Checks that the runtime overlap check of the loop vectorizer falls
 * back to the original order whenever the arrays overlap. Prints TEST PASS / TEST FAIL. */
#include <stdint.h>
#include <stdio.h>
#include <math.h>
#include "arm_math.h"

#define N_MAX 96
#define PAD 16
#define BUF (N_MAX + 2 * PAD)

/* Negative control: -DALIAS_TEST_LIE=restrict tells the compiler the arrays never
 * overlap, which is false here, so that build must FAIL (shows the test can catch
 * a reordering that ignores the overlap). */
#ifndef ALIAS_TEST_LIE
#define ALIAS_TEST_LIE
#endif
#define R ALIAS_TEST_LIE

/* ---- kernels under test (optimized) ---- */
__attribute__((noinline)) void upd_i32(int32_t *R pb, const int32_t *R px, int32_t w, uint32_t n) {
  for (uint32_t i = 0; i < n; i++) pb[i] += w * px[i];
}
__attribute__((noinline)) void upd_f32(float *R pb, const float *R px, float w, uint32_t n) {
  for (uint32_t i = 0; i < n; i++) pb[i] = __builtin_fmaf(w, px[i], pb[i]);
}
__attribute__((noinline)) void copy_f32(float *R dst, const float *R src, uint32_t n) {
  for (uint32_t i = 0; i < n; i++) dst[i] = src[i];
}

/* ---- references (no optimization: program order) ---- */
__attribute__((optnone, noinline)) void ref_upd_i32(int32_t *pb, const int32_t *px, int32_t w, uint32_t n) {
  for (uint32_t i = 0; i < n; i++) pb[i] += w * px[i];
}
__attribute__((optnone, noinline)) void ref_upd_f32(float *pb, const float *px, float w, uint32_t n) {
  for (uint32_t i = 0; i < n; i++) pb[i] = __builtin_fmaf(w, px[i], pb[i]);
}
__attribute__((optnone, noinline)) void ref_copy_f32(float *dst, const float *src, uint32_t n) {
  for (uint32_t i = 0; i < n; i++) dst[i] = src[i];
}

static int32_t bi[BUF], ri[BUF];
static float bf[BUF], rf[BUF];
static volatile int32_t shifts[] = {-9, -8, -5, -4, -3, -2, -1, 0, 1, 2, 3, 4, 5, 8, 9, 15, 16};
static volatile uint32_t lens[] = {0, 1, 2, 3, 4, 5, 7, 8, 9, 15, 16, 17, 31, 64};

static void fill(void) {
  for (int i = 0; i < BUF; i++) {
    bi[i] = ri[i] = (int32_t)(i * 2654435761u >> 7) - 1000000;
    bf[i] = rf[i] = (float)((i * 37) % 101) * 0.03125f - 1.5f;
  }
}
static int same(void) { /* bitwise (no libc memcmp in this environment) */
  for (int i = 0; i < BUF; i++) {
    union { float f; uint32_t u; } x = {bf[i]}, y = {rf[i]};
    if (bi[i] != ri[i] || x.u != y.u) return 0;
  }
  return 1;
}

/* arm_lms_f32 with pCoeffs inside the state buffer, against a plain sequential copy of
 * the algorithm (tolerance: the optimized build may split the dot product). */
#define TAPS 16
#define BLK 8
static float st[TAPS + BLK + 2 * TAPS], st_r[TAPS + BLK + 2 * TAPS];
static float in[BLK], refin[BLK], out[BLK], err[BLK], out_r[BLK], err_r[BLK];
__attribute__((optnone, noinline)) static void ref_lms(float *pState, float *pCoeffs, float mu,
                                                     const float *pSrc, const float *pRef,
                                                     float *pOut, float *pErr) {
  float *pStateCurnt = &pState[TAPS - 1];
  for (int n = 0; n < BLK; n++) {
    *pStateCurnt++ = pSrc[n];
    float acc = 0.0f;
    for (int k = 0; k < TAPS; k++) acc += pState[n + k] * pCoeffs[k];
    pOut[n] = acc;
    float e = pRef[n] - acc;
    pErr[n] = e;
    float w = e * mu;
    for (int k = 0; k < TAPS; k++) pCoeffs[k] += w * pState[n + k];
  }
  for (int k = 0; k < TAPS - 1; k++) pState[k] = pState[BLK + k];
}
static int lms_case(int off) {
  for (unsigned i = 0; i < sizeof st / sizeof st[0]; i++) st[i] = st_r[i] = (float)((i * 13) % 7) * 0.0625f;
  for (int i = 0; i < BLK; i++) { in[i] = (float)(i % 5) * 0.25f - 0.5f; refin[i] = (float)(i % 3) * 0.125f; }
  arm_lms_instance_f32 S;
  arm_lms_init_f32(&S, TAPS, st + off, st, 0.01f, BLK); /* (coeffs, state); clears the state part of st */
  for (unsigned i = 0; i < sizeof st / sizeof st[0]; i++) st_r[i] = st[i];
  arm_lms_f32(&S, in, refin, out, err, BLK);
  ref_lms(st_r, st_r + off, 0.01f, in, refin, out_r, err_r);
  for (unsigned i = 0; i < sizeof st / sizeof st[0]; i++)
    if (fabsf(st[i] - st_r[i]) > 1e-4f * (1.0f + fabsf(st_r[i]))) {
      printf("  st[%u]: %d vs ref %d (x1e6)\n", i, (int)(st[i] * 1e6f), (int)(st_r[i] * 1e6f));
      return 0;
    }
  for (int i = 0; i < BLK; i++)
    if (fabsf(out[i] - out_r[i]) > 1e-4f * (1.0f + fabsf(out_r[i]))) {
      printf("  out[%d]: %d vs ref %d (x1e6)\n", i, (int)(out[i] * 1e6f), (int)(out_r[i] * 1e6f));
      return 0;
    }
  return 1;
}

int test_main(void) {
  int cases = 0, fails = 0;
  for (unsigned a = 0; a < sizeof shifts / sizeof shifts[0]; a++)
    for (unsigned b = 0; b < sizeof lens / sizeof lens[0]; b++) {
      int s = shifts[a]; uint32_t n = lens[b];
      fill(); upd_i32(bi + PAD, bi + PAD + s, 3, n); ref_upd_i32(ri + PAD, ri + PAD + s, 3, n);
      upd_f32(bf + PAD, bf + PAD + s, 0.75f, n); ref_upd_f32(rf + PAD, rf + PAD + s, 0.75f, n);
      cases++; if (!same()) { fails++; printf("FAIL upd shift %d len %u\n", s, (unsigned)n); }
      fill(); copy_f32(bf + PAD, bf + PAD + s, n); ref_copy_f32(rf + PAD, rf + PAD + s, n);
      cases++; if (!same()) { fails++; printf("FAIL copy shift %d len %u\n", s, (unsigned)n); }
    }
  static volatile int offs[] = {TAPS + BLK + 8, 0, 1, 2, 4, 8, 15, 16, 20};
  for (unsigned i = 0; i < sizeof offs / sizeof offs[0]; i++) {
    cases++;
    if (!lms_case(offs[i])) { fails++; printf("FAIL lms coeff offset %d\n", offs[i]); }
  }
  printf("alias_test: %d cases, %d failed\n", cases, fails);
  printf(fails ? "TEST FAIL\n" : "TEST PASS\n");
  return fails != 0;
}
