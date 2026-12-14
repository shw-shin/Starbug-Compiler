# 2026-11-28: Coverage, ILP and correctness with the fixed LLVM baseline (plan 2.9)

English | [한국어](README.ko.md)

## Baseline decision

**From here on, "LLVM baseline" = the team's Makefile defaults + `-mllvm -starbug-vliw-layout-predict-cond-branch=false`** (layout pass on, conditional-branch size prediction off). This is the setting that reproduces the team's V2 headline numbers exactly (2.7). The pinned commit's default (predict on) is kept in every table as "default" for comparison. Decided by the user on 2026-11-28.

## Method

| Step | Details |
| --- | --- |
| Baseline build | `tools/build_baseline.sh`: all 10 benchmarks in a copy of `embench_starbug`, `EXTRA="-mllvm -starbug-vliw-layout-predict-cond-branch=false"`, then side files and the static bundle check (`verify-starbug` only). 10 ELFs, **0 unsafe bundles** |
| RTL | `scripts/run_bench.sh runlist_baseline.txt verilator` (10 runs on `starbug`, about 20 s). Other builds' RTL numbers are reused from 2.6 (`2026-11-28-embench/verilator`) and 2.7 (`2026-11-28-llvm-diff/verilator`) |
| Coverage/ILP | `tools/profile_all.sh`: the team's `starbug_profile.py` (Spike `-g` PC histogram joined with the static bundle map) and `starbug_straddle.py` (execution-weighted line crossing) for 4 builds × 10 benchmarks: hand-scheduled, LLVM V1 (layout off), LLVM default, LLVM baseline. 80 Spike runs in 4 s |
| Analysis | `tools/analyze_ilp.py` → [`results.md`](results.md) (tables A–E) |

Definitions (the team's, `02-results.md` §4): ILP = payload instructions / issue cycles, a bundle counting as one cycle and the hint not counted; coverage = share of payload issued inside bundles. Spike runs a hint as a NOP and does not model the I-cache, so it counts a bundle that crosses a 64 B line as bundled although the RTL fetch unit declines it and runs it scalar (1.9). Table D/D2 measure that gap.

## Results

### 1. The team's issue-slot table is reproduced exactly

The team's `02-results.md` §4 (dominant function, V1 build): **hand ILP and coverage, clang ILP and coverage for 10 benchmarks: 40/40 values identical.** Including the `rfft512` row the team calls "the coverage argument in one line" (hand-scheduled 1.000 / 0.0%, compiled 2.316 / 81.4%). The whole-program numbers quoted in the same section also match (biquad_n1/n128: V1 1.187 / 1.371, hand 1.227 / 1.379).

### 2. Baseline speedups (RTL, Verilator)

| | hand × | baseline × | baseline / hand | baseline × same core |
| --- | ---: | ---: | ---: | ---: |
| 5 headline | 1.465 | **1.402** | 0.956 | 1.638 |
| 10 benchmarks | 1.404 | **1.366** | 0.974 | 1.583 |

The 5 headline values equal the team's V2 (2.7). For 10 benchmarks the team only has V1 (1.316×); the baseline is 1.366×. `rfft512` and `rfft2048` are faster than hand-scheduled (1.069, 1.103), as in the team's tables; `lms_n128` is the weakest (0.854 of hand).

### 3. The layout pass lowers Spike ILP but removes declined bundles

Dominant-function ILP drops from V1 to the baseline (biquad_n128 2.141 → 1.941, rfft 2.316 → 2.036, fir_n128 1.423 → 1.421), yet RTL cycles fall (biquad_n128 3,279 → 3,134, rfft512 23,984 → 23,775). Table D2 shows why: counting declined bundles as scalar, the V1 **effective** ILP is far lower (rfft512 2.316 → 1.782, biquad_n128 2.141 → 1.830), while the baseline loses almost nothing (rfft 2.036 → 2.036, biquad 1.941 → 1.941). The pass gives up bundles to keep the remaining ones inside a line. So **Spike ILP alone ranks the builds wrongly**; the straddle correction is needed whenever builds with different layouts are compared. The hand-scheduled code has many declined bundles too (rfft2048 2.616 → 2.024 effective).

Line crossing in the baseline's dominant function (execution-weighted): biquad, lms_n128, rfft 0–0.1%; fir 10–12%; lms_n1 12%; dct4 14%. fir is where remaining straddles cost the most bundles, but the team found that cutting them barely changes cycles (03-compiler §5: 0.34% for fir, 16 → 5 straddles).

### 4. Where the compiler loses to hand-scheduled code (dominant function, baseline vs hand)

| kernel | hand ILP / cov | baseline ILP / cov | note |
| --- | --- | --- | --- |
| biquad | 2.608 / 95.6% | 1.941 / 83.7% | biggest ILP gap, but cycles within 2% (straddles eat the hand code's lead: effective 2.102 vs 1.941) |
| dct4 | 1.33 / 44% | 1.10 / 17–18% | lowest coverage; also the dct4_512 SNR failure |
| fir | 1.560 / 67.8% | 1.421 / 58.9% | single memory lane (lane 0) limits both |
| lms | 1.462 / 55.0% | 1.268 / 42.0% | largest cycle gap (0.854 of hand) |
| rfft | 2.616 / 87.3% (2048); 1.000 / 0% (512) | 2.042 / 76.3% | compiler beats hand on cycles for both sizes |

These are the inputs for 3.3 (per-kernel bottlenecks).

### 5. Correctness

All 50 RTL runs of the 5 builds (scalar, hand, V1, default, baseline) PASS their SNR check except **dct4_512 on all three LLVM builds (114 dB < 118 dB threshold)**, as the team's 02-results §1 footnote says. The SNR is identical across the three LLVM builds, so it comes from the compiled arithmetic, not from bundling or layout. Spike gives the same PASS/FAIL as RTL for all 40 profiled runs (37 PASS, the 3 LLVM dct4_512 FAIL).

## Limits

- Spike ILP ignores stalls (FPU latency, single load/store lane, cache misses). It measures issue slots, not cycles; RTL cycles are in table A.
- The straddle correction (D2) assumes a declined bundle costs exactly its members' scalar issue; hint cycles are left out as in the team's table.
- The dominant function per benchmark follows the team's choice (§4); for rfft it is `arm_radix8_butterfly_f32`, not the whole FFT.

## Files

| Path | Contents |
| --- | --- |
| `tools/build_baseline.sh` | baseline build (10 benchmarks) + static check |
| `runlist_baseline.txt`, `verilator/` | RTL runs of the baseline |
| `tools/profile_all.sh`, `profiles/<build>/` | Spike profiles and straddle reports (text + JSON) |
| `tools/analyze_ilp.py`, `results.md` | analysis tables A–E |
| `logs/` | build and static-check logs |

## Reproduce

```bash
source scripts/env.sh
E=experiments/2026-11-28-coverage-ilp
$E/tools/build_baseline.sh
scripts/run_bench.sh $E/runlist_baseline.txt build/experiments/2026-11-28-coverage-ilp/verilator -j 8
$E/tools/profile_all.sh
python3 $E/tools/analyze_ilp.py > build/experiments/2026-11-28-coverage-ilp/results.md
```

Needs the ELFs of `2026-11-28-embench` (`tools/build.sh`) and `2026-11-28-llvm-diff` (`tools/build_variants.sh`, for `layout_off`); see their Reproduce sections. The patched `build/llvm` (`starbug-phase4`) can be used: with all new options off its output is byte-identical to the pinned compiler's.

Compare `summary.tsv` (CCNT, result, SNR) with the committed `verilator/summary.tsv` and `results.md` with the committed one; `profile_all.sh` rewrites `profiles/` and `build_baseline.sh` rewrites `logs/` in place (`git diff`). `analyze_ilp.py` reads the committed RTL summaries of this experiment, 2.6 and 2.7.

The committed output was made with `compiler/starbug-llvm` at `lock-base`; its `starbug-phase4` checker rule parses some hand-scheduled bundles differently, so for an exact match run with `git -C compiler/starbug-llvm switch --detach lock-base` (back: `git -C compiler/starbug-llvm switch starbug-phase4`).
