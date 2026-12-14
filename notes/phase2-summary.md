# Phase 2 summary: reproducing the Starbug LLVM compiler

English | [한국어](phase2-summary.ko.md)

Written: 2026-11-28 · Status: **complete**. Per-task details in the phase 2 table of [`plan.md`](plan.md); experiment records in `experiments/2026-11-28-*/`. Hardware facts from phase 1: [`phase1-summary.md`](phase1-summary.md).

## 1. Bottom line

- **The team's evaluation numbers are reproduced exactly** from the pinned sources (`leomarek/llvm-project` `4a1edc71c7c9`, `rvru/cvw@lm/fp` `a3daf96b`) and the team's own Makefiles:
  - GCC scalar and hand-scheduled: equal to the team's Questa CSV in **30/30** cases, down to the cycle. Hand-scheduled geomean **1.465×**.
  - LLVM V2 (the midterm headline): **5/5** equal, geomean **1.402×**, LLVM/hand 0.956.
  - LLVM V1 (no layout pass): **10/10** equal.
  - The team's issue-slot table (Spike ILP and coverage of the dominant function): **40/40** values equal.
- **One condition is not as documented.** The team's headline LLVM numbers come from the layout pass with conditional-branch size prediction **off** (`-mllvm -starbug-vliw-layout-predict-cond-branch=false`). The pinned commit's default, and the team's document, say it is on. With the default, the geomean is 1.387×.
- **Questa = Verilator.** The 80 benchmark runs on the team's original RTL in server Questa 2023.2 match local Verilator in cycles, PASS/FAIL, SNR and end time (80/80).
- **LLVM baseline for phases 3–4 (decided 2026-11-28)**: the team's Makefile defaults + predict off. Geomean 1.402× (5) and 1.366× (10).

## 2. Results by task

| # | Task | Result | Record |
| --- | --- | --- | --- |
| 2.1 | Build the LLVM fork | `scripts/build_llvm.sh` → `build/llvm` (LLVM 23.0.0git, Release, clang + RISC-V only), 25.5 min at `-j8`; `starbug-vliw` CPU present | `plan.md` 2.1 |
| 2.2 | Test compile | team's 3 `starbug-tests` and dp/fir/fft compile; dp/fir/fft outputs equal 1.7's on Spike and RTL | `experiments/2026-11-28-llvm-smoke/` |
| 2.3 | Static bundle check | 0 unsafe bundles; line-crossing bundles remain (fir 10, fft 20 static) | same |
| 2.4 | Build CMSIS-DSP three ways | 10 benchmarks × (scalar, empty, hand, LLVM, empty-LLVM) = 50 ELFs with the team's Makefile targets; illegal bundles in 4/10 hand-scheduled, 0/10 LLVM (= midterm) | `experiments/2026-11-28-embench/` |
| 2.5 | Verilator benchmark runner | `scripts/run_bench.sh`: one model per config, `+ElfFile`, parallel; 80 runs in ~3 min | same |
| 2.6 | `mcycle` speedups | hand 1.465×, LLVM default 1.387× (5, team method); same core hand 1.713×, LLVM 1.621× | same, `results_verilator.md` |
| 2.7 | Compare with the midterm | GCC/hand 30/30; LLVM difference traced to the predict option → V2 5/5, V1 10/10 | `experiments/2026-11-28-llvm-diff/` |
| 2.8 | Questa vs Verilator | 80/80 identical (team's original RTL, Questa 2023.2 on `<rice-server>`) | `experiments/2026-11-28-embench/questa/` |
| 2.9 | Coverage/ILP, SNR | baseline fixed (predict off); team issue-slot table 40/40; straddle-corrected ILP; SNR fail only dct4_512 on LLVM | `experiments/2026-11-28-coverage-ilp/` |

## 3. Reproduced numbers (RTL cycles, team method: scalar on `rv32gc`)

| benchmark | scalar | hand | LLVM baseline | hand × | baseline × | baseline / hand |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| `fir_n128` | 233,653 | 121,898 | 126,546 | 1.917 | 1.846 | 0.963 |
| `biquad_n128` | 4,635 | 3,079 | 3,134 | 1.505 | 1.479 | 0.982 |
| `lms_n128` | 497,726 | 295,351 | 345,839 | 1.685 | 1.439 | 0.854 |
| `dct4_512` | 64,849 | 50,903 | 54,972 | 1.274 | 1.180 | 0.926 |
| `rfft512` | 27,739 | 25,422 | 23,775 | 1.091 | 1.167 | 1.069 |
| **geomean (5)** | | | | **1.465** | **1.402** | **0.956** |
| geomean (10) | | | | 1.404 | 1.366 | 0.974 |

All five rows equal the team's numbers. Full 10-benchmark tables: `experiments/2026-11-28-coverage-ilp/results.md` (A).

| LLVM setting | geomean (5) | equal to team |
| --- | ---: | --- |
| layout on, predict off (**baseline**) | 1.402 | V2 5/5 |
| layout on, predict on (pinned default) | 1.387 | 0/5 |
| layout off | (10-bench V1) | V1 10/10 |

## 4. Facts established in phase 2

| Item | Finding | Evidence |
| --- | --- | --- |
| Determinism | The same object compiled 3 times is byte-identical | 2.6 |
| Where the difference arose | Everything before the layout pass matches the team (V1 10/10); the only difference was the predict option | 2.7 |
| Scalar baseline | The same scalar ELF is 3.6–30.6% slower on `starbug` (branch prediction off) than on `rv32gc`. The team method compares against the faster core (conservative): same-core speedups are hand 1.713×, baseline 1.638× (5) | 2.6, 2.9 |
| Spike ILP vs RTL | Spike counts line-crossing bundles as bundled; the RTL runs them scalar. The layout pass lowers Spike ILP (V1 → baseline, rfft 2.316 → 2.036) but removes declined bundles, so effective ILP rises (V1 effective 1.782). Compare builds with the straddle correction | 2.9 D/D2 |
| Correctness | All runs pass SNR except dct4_512 on every LLVM build (114 dB < 118); identical across LLVM settings, so not caused by bundling or layout. Same as the team's footnote. Known limit, not investigated (decision 2026-11-28: the goal is reproducing the team, and the team knew) | 2.6, 2.9 |
| Static legality | Hand-scheduled 4/10 binaries have illegal bundles yet pass on RTL; LLVM 0/10 | 2.4, 2.9 |
| Simulator | Questa = Verilator for all 80 benchmark runs (2.8) and the phase 1 runs (1.10) | 1.10, 2.8 |

## 5. Lessons about measurement

- **Record every compiler option, including defaults.** One `cl::opt` whose value the documents misstate changed the headline by 1%. Reproduction succeeded only after narrowing stage by stage (layout off → option combinations).
- **Kernel-region `mcycle` from the benchmark harness is enough**; no wrapper needed for CMSIS-DSP (unlike 1.7).
- **Issue-slot ILP is not a performance model.** Use RTL cycles for speed and Spike only for coverage, with the straddle correction.
- **Whole-program profiles flatter the compiler** (it bundles the harness). Report the dominant function, as the team does.
- **Tools around the toolchain break too**: GNU objdump 2.44 crashes on float tables; Verilator switches the end-time unit from us to ns for short runs; ELFs with the same name in different builds overwrote each other's logs. Each is fixed in the scripts.

## 6. What is left, and limits

| Item | Status | Next |
| --- | --- | --- |
| The team's §2.1 "`-mno-relax`, layout off" column and the §4.4 "predict on" straddle row | Not reproduced by any setting tried; measurement condition unknown | 3.1 (record as unexplained) |
| `starbug-tests/build/*.s` byte-for-byte | Generated by an earlier commit (`e1ee762`); not built | optional |
| Team's Questa version | Unknowable; ours is 2023.2 | accepted limit |
| Per-kernel bottlenecks (lms 0.854 of hand, dct4 coverage 17–18%) | Measured, not explained | 3.3 |

## 7. What was built

| Kind | Location |
| --- | --- |
| LLVM build script | `scripts/build_llvm.sh` → `build/llvm` |
| Verilator benchmark runner | `scripts/run_bench.sh` |
| Benchmark build (with objdump fallback) | `experiments/2026-11-28-embench/tools/build.sh` |
| Analysis | `experiments/2026-11-28-embench/tools/analyze.py`, `experiments/2026-11-28-llvm-diff/tools/compare_team.py`, `experiments/2026-11-28-coverage-ilp/tools/analyze_ilp.py` |
| Variant builds | `experiments/2026-11-28-llvm-diff/tools/build_{variants,layout_options}.sh`, `experiments/2026-11-28-coverage-ilp/tools/build_baseline.sh` |
| Spike profiling | `experiments/2026-11-28-coverage-ilp/tools/profile_all.sh` (team's `starbug_profile.py`, `starbug_straddle.py`) |
| Questa package and comparison | `experiments/2026-11-28-embench/tools/make_package.sh`, `questa-pkg/`, `tools/compare_questa.py` |

## 8. Implications for phase 3 onward

- **Baseline**: every phase 3–4 comparison uses the predict-off build, with the pinned default reported alongside. Phase 4 improvements are measured on RTL cycles against it (10 benchmarks, same harness).
- **3.1**: differences from the team are now limited to two unexplained tables and one misdocumented option default.
- **3.3**: priorities from 2.9: lms (largest cycle gap), fir (single memory lane, remaining straddles 12%). dct4 (lowest coverage, 17–18%) stays a measured fact but is not a priority; its SNR fail is a known limit, not investigated. biquad has the largest ILP gap but cycles within 2%.
- **Phase 4**: the predict option helps some kernels (dct4, rfft) and hurts others (fir, biquad, lms); the team's proposed fixed-point branch-size model would replace this guess. Straddles cost little in cycles (team: 0.34% for fir), so they are a low-priority target.
