# Plan 3.1: reproduced vs reported numbers, and why they differ

English | [한국어](phase3-1-differences.ko.md)

Written: 2026-11-28. Scope: every numeric claim in the team's documents that phases 1–3.1 could check: the hardware and integer-kernel claims C1–C10 (phase 1 report §3), and the paper notes in `compiler/starbug-llvm/docs/paper/` (02-results, 03-compiler, 06-threats). Sources of our numbers are in the last column.

## 1. Bottom line

- **Almost every number reproduces exactly.** All cycle tables (GCC scalar, hand-scheduled, LLVM V1 and V2), the issue-slot table, the ablation table, the code-size table, the static legality counts and the SNR failure equal the team's values from the pinned sources.
- **Four places where the documents and the measurements disagree**, each with a known cause:
  1. The headline LLVM numbers need `-starbug-vliw-layout-predict-cond-branch=false`; the documents say the default (on) was used (2.7).
  2. "Geomean size ratio 1.057×" is a ratio of all allocated bytes, not of code (text: 1.147×) (3.1 b).
  3. "fir straddles 16 → 5" compares a whole-ELF count with a one-function count (same function: 7 → 5) (3.1).
  4. Phase 1: "verified with Verilator" does not hold for the current RTL, and the upper end of "1.5–4×" (early simulator estimate) is not reached on RTL (maximum 2.46×).
- **Two tables do not reproduce and the cause is unknown**: the `-mno-relax`, layout-off column (02 §2.1) and the "predict on" straddle row (03 §4.4). Both docs and compiler commit date from the same day with no later commit, so an uncommitted state is the likely source; it cannot be checked. The conclusions resting on the first (`-mno-relax` costs fir ~6%; "+2.97%") are unverified.
- **One claim cannot be reproduced**: "the unroll knee is 8" (the unroll knobs change no binary, neither the 10 CMSIS benchmarks nor the team's own integer sweep kernels; 3.1 c, 3.5).

## 2. Claim by claim

✅ reproduced exactly · ≈ reproduced approximately · ⚠ reproduced, but the documents describe it wrongly · ❌ not reproduced · ⬜ not tested / not testable

### 2.1 Hardware and hand-scheduled integer kernels (phase 1)

| # | Claim (source) | Verdict | Our result / cause | Where |
| --- | --- | --- | --- | --- |
| C1 | Verified with Questa and Verilator (CASS abstract, Summit abstract) | ❌ (Verilator part) | Current RTL does not build in Verilator without a fix (duplicate declaration in `cache.sv`, regfile paths); Questa only warns. With the fix, Verilator = Questa in all runs | phase 1 report §4.2, 1.10, 2.8 |
| C2 | 4-wide parallel issue, int RF 8R/4W | ✅ | 12 instructions in 6 cycles; cross-bundle forwarding on all lanes | phase 1 §4.5 |
| C3 | Line-crossing bundles rejected and run in order | ✅ (line condition) | Rejected bundles = line-crossing bundles. N>4 and branch-target conditions not tested | phase 1 §4.4, 4.6 |
| C4 | No interlock inside a bundle | ⬜ | Not tested | — |
| C5 | Memory only in lane 0, one per bundle | ≈ | Lane-0 memory works; worker-lane memory being dropped not tested | phase 1 §4.5 |
| C6 | dp 1.51 / fir 1.38 / fft 1.22 | ≈ | Warm: 1.467 / 1.374 / 1.250 (geomean 1.361 vs 1.365). Method of the team figure not documented | 1.7 |
| C7 | Integer kernels 1.24–1.51× | ≈ | Upper end matches warm dp; 1.24 of unknown origin | 1.7 |
| C8 | 38% geomean on three DSP benchmarks | ≈ | Warm geomean 36.1% | 1.7 |
| C9 | 1.5–4× (early simulator) | ❌ (upper end) | Integer kernels: RTL maximum 1.47×. FP DSP kernels (2.6): hand up to 1.92× (team method) or 2.46× (same core), so the lower end is reached but nothing near 4× | 1.7, 2.6 |
| C10 | Compressed instructions inside bundles | ✅ | Expanded before decode | phase 1 §4.4 |

### 2.2 Compiler and DSP benchmarks (paper notes)

| Claim (section) | Verdict | Our result / cause | Where |
| --- | --- | --- | --- |
| Headline V2 table: 5 benchmarks, geomean 1.40× compiled, 1.47× hand, 95.6% recovered (02 §1, §10.1, §10.6) | ⚠ | Cycle-exact 5/5 and 1.402 / 1.465 / 0.956, **but only with predict off**; the documented default (on) gives 1.387 | 2.6, 2.7 |
| GCC scalar and hand-scheduled cycles (team CSV) | ✅ | 30/30 cycle-exact | 2.6 |
| V1 ten-benchmark table (02 §3) | ✅ | 10/10 | 2.7 |
| Layout pass worth +1.98% geomean, +4.4% best (02 §2, §10.5) | ✅ | Follows from V1 and V2 both matching | 2.7 |
| `-mno-relax` table: layout on column (02 §2.1) | ⚠ | 5/5 with predict off (as above) | 2.7 |
| `-mno-relax` table: layout off column; "`-mno-relax` costs fir ~6%"; "+2.97% defensible" (02 §2.1) | ❌ | No setting matches (ours 126,564 / 3,232 / 354,277 / 55,186 / 23,708 vs team 134,774 / 3,213 / 361,975 / 54,601 / 24,048). In our build `-mno-relax` makes fir slightly faster. Cause unknown; docs and compiler commit both 2026-08-30, no later commit | 2.7, 3.1 |
| Issue-slot table, ILP and coverage (02 §4) incl. rfft512 hand 0.0% vs compiled 81.4% (§10.3) | ✅ | 40/40 | 2.9 |
| rfft512 compiled 6.9% faster than hand (§10.3) | ✅ | 1.069 | 2.6 |
| Ablation table (02 §5), "debug info cost three quarters of bundling, 156 → 40" (§10.4) | ✅ | 24/24 with layout off (the table predates the layout pass); blank dct4 `-g` cells filled (114/116/230/233) | 3.1 (a) |
| SNR: dct4_512 fails on all clang builds (02 §6.1, 06 §2) | ✅ | 114 dB < 118 in every LLVM build; known limit, not investigated (decision 2026-11-28) | 2.6, 2.9 |
| Static legality: 0/10 compiled vs 4/10 hand illegal (02 §7, §10.2) | ✅ | Same 4 benchmarks | 2.4 |
| Code size of hand-scheduled binaries, suite total +19,898 B (02 §8) | ✅ | 30/30 | 3.1 (b) |
| "Geomean size ratio 1.057×" (02 §8) | ⚠ | Equals the ratio of all allocated bytes; the text ratio is 1.147× | 3.1 (b) |
| FPGA area (02 §9) | ⬜ | No Vivado here; the team itself questions the baseline column | — |
| Straddle table, "predict off" row: fir 5, biquad 0, lms 6 (03 §4.4) | ✅ | Kernel-function counts of our baseline | 2.7 |
| Straddle table, "predict on" row: 9, 6, 15 (03 §4.4) | ❌ | Ours 5, 2, 11 (kernel functions). Cause unknown; dct4/rfft not compared (counted functions not documented) | 2.7 |
| "Cutting fir's straddles 16 → 5 bought 0.34%" (03 §5) | ⚠ | 0.34% equal; 16 = whole V1 ELF, 5 = `arm_fir_f32` in V2. Same function: 7 → 5 | 3.1 |
| "Unroll knee is 8 (max 16)" (03 §6) | ❌ | CMSIS: factor/max 4/8, 16/32, 64/512 give byte-identical code for all 10 benchmarks (runtime-trip loops use LLVM's default count 8). Integer kernels with the team's own `sweep.py` settings (factor 1–32, `force-unroll=true`): also identical code in all 4 kernels. No knee can be measured with the pinned compiler | 3.1 (c), 3.5 |
| Integer-kernel static table `bench/results.json` (13 kernels) | ⚠ | 13/13 equal in all 12 statistics, but only with the layout pass off: it was made before the layout-pass commit. With the pinned default, 0/13 | 3.5 |
| Speedups are measured against a GCC scalar baseline (06 §6, 08 §1.2) | ✅ (addressed) | clang scalar on the same core is as fast as GCC (geomean 1.000 on 10; 0.953 on 5), so vs clang the speedup is 1.719 (5) / 1.584 (10); bundling alone (compat) 1.309 / 1.300 | 3.5 |
| `force-unroll` and the machine pipeliner change nothing on these kernels (03 §6) | ✅ | Consistent with (c) | 3.1 (c) |
| lms trails hand by 17% (06 §4) | ✅ | 0.854 of hand (1/0.854 = 1.17) | 2.9 |
| `biquad_sos3_n1` 0.79×, hand 0.926× (06 §9) | ✅ | 159 / 136 vs scalar 126 | 2.9 |
| Single configuration, simulator, run (06 §12) | ✅ (addressed) | Deterministic (3 identical compiles); Verilator = Questa 80/80 | 2.6, 2.8 |

## 3. What this means for the rest of phase 3

- The reproduction is complete enough to analyse: no unexplained difference touches the baseline numbers.
- When quoting the team, use the corrected statements above (predict off, alloc ratio, same-function straddle counts).
- 3.5 can try the unroll claim on the integer kernels in `rvr-starbug/bench`, which have constant trip counts.
- Records: `experiments/2026-11-28-claims-audit/` (this task), `experiments/2026-11-28-llvm-diff/`, `experiments/2026-11-28-coverage-ilp/`, [`phase1-verilator-report.md`](phase1-verilator-report.md), [`phase2-summary.md`](phase2-summary.md).
