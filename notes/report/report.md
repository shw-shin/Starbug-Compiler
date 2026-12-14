# Reproducing and improving Starbug: phases 1–4

English | [한국어](report.ko.md)

Written: 2026-11-29. One document for the whole project, with figures. It is built from the phase summaries, which hold every detail and record:
- [`phase1-summary.md`](../phase1-summary.md) and [`phase1-verilator-report.md`](../phase1-verilator-report.md);
- [`phase2-summary.md`](../phase2-summary.md);
- [`phase3-summary.md`](../phase3-summary.md) with [`phase3-1-differences.md`](../phase3-1-differences.md) and [`phase3-2-compiler-structure.md`](../phase3-2-compiler-structure.md);
- [`phase4-summary.md`](../phase4-summary.md).

Background on Starbug: [`starbug-summary.md`](../starbug-summary.md). Figures are made by [`make_figures.py`](make_figures.py) from committed data. Each figure is followed by its numbers as a table.

## Contents

1. [Starbug and the goal](#1-starbug-and-the-goal)
2. [How everything was measured](#2-how-everything-was-measured)
3. [Phase 1: the hardware](#3-phase-1-the-hardware)
4. [Phase 2: the compiler and the team's numbers](#4-phase-2-the-compiler-and-the-teams-numbers)
5. [Phase 3: analysis](#5-phase-3-analysis)
6. [Phase 4: improvements](#6-phase-4-improvements)
7. [Corrections made along the way](#7-corrections-made-along-the-way)
8. [Claims for a report, and their limits](#8-claims-for-a-report-and-their-limits)
9. [Open items, limits and alternatives](#9-open-items-limits-and-alternatives)
10. [Where everything is](#10-where-everything-is)

## 1. Starbug and the goal

**Starbug** is a hint-based 4-wide VLIW built on the CORE-V Wally RISC-V core by a Rice ECE team.
- The 16-bit RISC-V HINT `c.li x0, N` tells the core that the next N instructions (1–4) are independent and may issue together as one bundle.
- On an ordinary RISC-V core the hint is a no-op, so the binary stays compatible.
- The hardware checks nothing inside a bundle, so safety is the compiler's job.
- The team built an LLVM back end (`-mcpu=starbug-vliw`) with a packetizer, which forms the bundles, and a layout pass, which keeps a bundle from crossing an I-cache line. They reported that it reaches 95.6% of their hand-scheduled code.

```
[c.li x0,N  (16-bit hint)] [instr 1] ... [instr N]      N = 1..4; lane 0 = first member
```

**Goal of this work**: reproduce the hardware and the compiler from the team's pinned sources (phases 1–2). Check every claim and find where the cycles go (phase 3). Then improve the compiler where the evidence points (phase 4).

```mermaid
flowchart LR
  P1["Phase 1 · Hardware<br/>RTL builds in Verilator<br/>bundles issue in parallel<br/>hand kernels reproduced"]
  P2["Phase 2 · Compiler<br/>LLVM fork built<br/>10 CMSIS-DSP benchmarks<br/>team tables reproduced"]
  P3["Phase 3 · Analysis<br/>every claim checked<br/>compiler and hardware read<br/>lms / fir bottlenecks"]
  P4["Phase 4 · Improvements<br/>6 candidates<br/>final build beats hand code<br/>verified on RTL, Spike, Questa"]
  P1 --> P2 --> P3 --> P4
```

## 2. How everything was measured

| Item | Choice |
| --- | --- |
| Hardware | `rvru/cvw@lm/fp` (`a3daf96b`), `starbug` and `rv32gc` configs |
| Simulator | Verilator 5.036 locally, after a 2-file fix that does not change behaviour. Cross-checked on server Questa Sim-64 2023.2 with the team's original RTL in phases 1, 2 and 4: identical down to the cycle and end time every time |
| Compiler | `leomarek/llvm-project` `4a1edc71c7c9`, built locally; phase 4 changes on a local branch, each behind an option that is off by default |
| Benchmarks | the team's 10 CMSIS-DSP benchmarks (Makefile targets unchanged); the team's 13 integer kernels (`bench/run_bench.py`); hand-scheduled dp/fir/fft (phase 1) |
| Cycles | `CCNT`/`mcycle` of the kernel region, one run per ELF (runs are deterministic) |
| Correctness | CMSIS SNR against the golden output; integer checksums against clang scalar; the team's bundle checker; Spike as a sequential reference |
| Speedup ("team method") | GCC scalar cycles on `rv32gc` / cycles on `starbug`, geomean over the team's 5 headline benchmarks (and over all 10) |

## 3. Phase 1: the hardware

**Question**: does the published RTL run, do bundles really issue in parallel, and do the team's hand-scheduled speedups hold?

- **Builds and runs**: the original RTL does not build in Verilator (a duplicate declaration in `cache.sv`, old register-file paths, lint warnings treated as errors). A 2-file fix on a local branch makes it build. On server Questa the original RTL, the fixed RTL and Verilator give identical results (21 runs, down to cycles and debug lines).
- **Bundles issue in parallel** (Figure 2): the same 12 instructions take 12 cycles as scalar code, 7 as bundles with a NOP between them, and 6 as bundles back to back. No NOP is needed.
- **Hand-scheduled speedups reproduce** (Figure 1). Warm I-cache: dot product 1.47×, FIR 1.37×, FFT 1.25×, against the team's 1.51 / 1.38 / 1.22. The team does not document its method.
- **Hardware facts the compiler depends on**:
  - a bundle that crosses a 64-byte I-cache line is silently declined and runs scalar;
  - compressed members are allowed;
  - branch prediction is off in the `starbug` config, so the scalar baseline differs between cores;
  - `minstret` does not count worker lanes.

![Figure 1](figures/fig1_phase1_handsched.png)

*Figure 1. Hand-scheduled integer kernels, speedup over scalar: team report vs reproduced on RTL (warm I-cache).*

| Kernel | Team report | Reproduced (warm) | Reproduced (cold) |
| --- | ---: | ---: | ---: |
| dot product | 1.51 | 1.467 | 1.15 |
| FIR | 1.38 | 1.374 | — |
| FFT | 1.22 | 1.250 | — |

![Figure 2](figures/fig2_phase1_bundle_issue.png)

*Figure 2. Bundle issue probe (1.9): cycles per loop iteration for the same 12 instructions.*

| Code | Cycles per iteration |
| --- | ---: |
| Scalar | 12 |
| Bundles, NOP between | 7 |
| Bundles back to back | 6 |

## 4. Phase 2: the compiler and the team's numbers

**Question**: do the team's published compiler numbers come out of the pinned sources?

- The LLVM fork builds (clang + RISC-V; 25 minutes). The 10 CMSIS-DSP benchmarks build with the team's Makefile targets as GCC scalar, hand-scheduled and LLVM binaries.
- **Exact reproduction**:
  - GCC scalar and hand-scheduled: 30/30 equal to the team's Questa CSV, down to the cycle;
  - LLVM V2 headline table: 5/5;
  - LLVM V1 (no layout pass): 10/10;
  - the issue-slot table: 40/40.
  Server Questa = local Verilator on all 80 benchmark runs.
- **One condition differs from the document**: the headline LLVM numbers need the layout pass's branch-size prediction **off** (`-starbug-vliw-layout-predict-cond-branch=false`). The pinned default and the team's text say on, which gives 1.387 instead of 1.402. The user fixed this setting as the **LLVM baseline** for phases 3–4.
- Figure 3: LLVM reaches 0.956 of the hand-scheduled geomean (1.402 vs 1.465). It is behind on lms (0.854) and dct4, and ahead on rfft512.

![Figure 3](figures/fig3_phase2_headline.png)

*Figure 3. The team's headline table, reproduced: speedup over GCC scalar on `rv32gc`.*

| Benchmark | GCC scalar cycles | Hand | LLVM baseline | Hand × | LLVM × | LLVM / hand |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| fir_n128 | 233,653 | 121,898 | 126,546 | 1.917 | 1.846 | 0.963 |
| biquad_n128 | 4,635 | 3,079 | 3,134 | 1.505 | 1.479 | 0.982 |
| lms_n128 | 497,726 | 295,351 | 345,839 | 1.685 | 1.439 | 0.854 |
| dct4_512 | 64,849 | 50,903 | 54,972 | 1.274 | 1.180 | 0.926 |
| rfft512 | 27,739 | 25,422 | 23,775 | 1.091 | 1.167 | 1.069 |
| **geomean (5)** | | | | **1.465** | **1.402** | **0.956** |

dct4_512 fails its SNR check (114 dB < 118) in every clang build, also without any Starbug option. It is a known clang issue, not investigated by decision, and it stays the same in every later phase.

## 5. Phase 3: analysis

**Question**: which claims hold, how do the compiler and hardware actually work, and where does LLVM lose cycles?

- **Every numeric claim checked** ([`phase3-1-differences.md`](../phase3-1-differences.md)). Almost all reproduce exactly. Several are described wrongly:
  - "1.057× size" is the ratio of allocated bytes, not code;
  - "16 → 5 straddles" compares a whole ELF with one function.
  Two tables stay unexplained, and "the unroll knee is 8" could not be tested, because the unroll knob changes no binary.
- **Compiler structure** ([`phase3-2-compiler-structure.md`](../phase3-2-compiler-structure.md)):
  - the packetizer is greedy, block-local, after register allocation, with no timing model;
  - loads never move above stores;
  - the layout pass only re-places hints, and its size model misjudges compressed branches.
- **Hardware probes (3.4)**: inside a bundle every lane sees the **hint's address** as PC. `auipc`, jumps and taken branches are wrong in any lane, including lane 0, which the team's contract allows. The compiler never bundles them. The hand-scheduled CMSIS code does, and passes by luck of layout. Dividers work in every lane.
- **Bottlenecks (3.3)**: hot loops were copied byte for byte into a test harness and timed on RTL. An in-order model with measured rules came within 1 cycle on 5 of 6 loops. The rules:
  - an accepted hint is free;
  - load → use and FP → use take 2 cycles;
  - a load right after a store waits +1;
  - the taken back-edge costs +2.
  **97% of the lms gap is one loop**, the coefficient update (Figure 4). There LLVM reuses one register per tap and stalls 22 cycles per iteration against hand's 10.
- **Validation gaps (3.5)**:
  - the 13 integer kernels run correctly on RTL for the first time (1.579× over clang scalar);
  - against a clang scalar baseline on the same core, CMSIS gains 1.72× (5), of which about 1.31× is the bundling mechanism itself.

![Figure 4](figures/fig4_phase3_hot_loops.png)

*Figure 4. Hot loops timed on RTL (cycles per 8 taps): the lms gap is the update loop.*

| Loop | Hand | LLVM | Model (hand / LLVM) |
| --- | ---: | ---: | ---: |
| lms filter | 30 | 30 | 30 / 29 |
| lms update | 41 | 53 | 38 / 53 |
| fir | 29 | 30 | 28 / 30 |

## 6. Phase 4: improvements

### 6.1 Candidates and where they act

The phase 3 evidence gave six candidates. They were done in the order the user chose: 4 → 3 → 1 → 2 → 5 → 6.

| # | Candidate | Outcome |
| --- | --- | --- |
| 4 | Checker: no PC-reading or control-flow instruction in **any** lane | tooling; hand-scheduled CMSIS: 6 → 36 unsafe bundles, LLVM: 0 |
| 3 | Layout pass: fixed-point branch sizes | +1.0% (5) |
| 1 | Latency-aware scheduling (no-code trial) | **no effect**; found that aliasing is the cause |
| 2 | Alias information before register allocation | **+8.8% (5)** |
| 5 | Why the unroll knobs do nothing | dead code; with the fix the knee is 4, not 8 |
| 6 | Several accumulators | +1.1%; led to the packetizer look-ahead, **+3.6%** |

```mermaid
flowchart TB
  SRC["C source (CMSIS-DSP, integer kernels)"] --> IR["LLVM IR optimisations"]
  IR --> LV["Loop vectorizer<br/><b>C2</b>: scalar interleave + runtime overlap check<br/>(no-alias copy of the loop)"]
  LV --> LU["Loop unroller<br/><b>C5</b>: honour the Starbug unroll factor"]
  LU --> MS["Pre-RA machine scheduler<br/>(C1 trial: borrowed models change nothing)"]
  MS --> RA["Register allocation"]
  RA --> PK["Starbug packetizer (forms bundles)<br/><b>C6</b>: look-ahead 64 → 4<br/>(team no-alias options act here: too late)"]
  PK --> LY["Starbug layout pass (hint placement)<br/><b>C3</b>: fixed-point branch sizes"]
  LY --> AS["Assembler / linker<br/>(linker relaxation: still open)"]
  AS --> CK["Bundle checker<br/><b>C4</b>: PC / control flow in any lane"]
  CK --> RUN["RTL (Verilator) · Spike · Questa"]
```

### 6.2 What each candidate found

- **C4, checker rule**: tooling only, no binary changes. It makes the checker match the hardware measured in 3.4.
- **C3, fixed-point branch sizes**:
  - The layout pass now sizes each compressible branch from its real distance, as the assembler does.
  - Its predicted hint offsets match the object files in every function; before, 10 of 29 per benchmark were wrong.
  - fir and lms lose all their kernel line-crossings, and fir_n128 is −3.2%.
  - It beats both settings of the predict option, so that choice no longer matters.
- **C1, latency (negative)**: four borrowed scheduling models (`-mtune`) leave the lms update loop unchanged and lower the 10-benchmark geomean. A copy of the source with `restrict` removes the stalls with no scheduling model at all: lms_n128 −21.3%. So the cause is aliasing (`pState` and `pCoeffs` may overlap in C), not latency.
- **C2, alias information** (the largest gain):
  - LLVM's loop vectorizer can already version a loop behind a run-time overlap check, but it never ran on Starbug. With no vector registers, the interleave factor is 1, so it exits silently. Upstream also refuses scalar interleaving that needs checks.
  - An option (`-starbug-vliw-scalar-interleave=4`) and a TTI hook (default off for every target) enable it.
  - The checked copy carries no-alias metadata, so the existing pre-RA scheduler can pipeline the loop.
  - lms_n128 −24.8%. A new overlap test (485 cases, including `arm_lms_f32` with overlapping arrays) passes, and a false-`restrict` control fails.
- **C5, unroll knobs**:
  - The target sets an unroll count, but `computeUnrollCount()` resets it before choosing, and the run-time count is set only where it is never read.
  - With an option that honours the count (Figure 8), the integer-kernel knee is **4**, not the team's 8.
  - CMSIS is unaffected: its loops have run-time trip counts, which the team excludes on purpose.
- **C6, accumulators and look-ahead**:
  - After C2 the filter loops already have two accumulators, enough for the 2-cycle FP latency.
  - The loop model showed 12–14 load → use stalls per iteration. The team's packetizer looks 64 instructions ahead and pulls each FMA next to its load.
  - Look-ahead 4 removes most of them (Figure 9): 50 → 38 model cycles per 16 taps on fir, against a memory floor of 34.

### 6.3 Results

The final build is the LLVM baseline + branch fixpoint + scalar interleave 4 + look-ahead 4 (user decision). Every intermediate step is identical to the next step's build with that option off, so the steps add up exactly (Figure 5).

![Figure 5](figures/fig5_phase4_steps.png)

*Figure 5. Geomean speedup (team method) step by step, against hand scheduling.*

| Build | 5 benchmarks | 10 benchmarks | LLVM / hand (5) | LLVM / hand (10) |
| --- | ---: | ---: | ---: | ---: |
| LLVM baseline (phase 2) | 1.402 | 1.366 | 0.956 | 0.974 |
| + branch fixpoint (C3) | 1.416 | 1.376 | 0.966 | 0.980 |
| + scalar interleave 4 (C2) | 1.540 | 1.534 | 1.051 | 1.093 |
| + look-ahead 4 (C6) = **final** | **1.596** | **1.585** | **1.089** | **1.129** |
| hand-scheduled | 1.465 | 1.404 | 1.000 | 1.000 |

![Figure 6](figures/fig6_phase4_vs_hand.png)

*Figure 6. Per benchmark: hand-scheduled cycles / LLVM cycles, phase 2 baseline vs final. LLVM is now faster on 9 of 10.*

| Benchmark | Hand | Baseline | Final | Hand / baseline | Hand / final |
| --- | ---: | ---: | ---: | ---: | ---: |
| lms_n1 | 3,619 | 4,035 | 2,637 | 0.897 | 1.372 |
| fir_n1 | 2,123 | 2,179 | 1,625 | 0.974 | 1.306 |
| lms_n128 | 295,351 | 345,839 | 231,411 | 0.854 | 1.276 |
| rfft2048 | 98,300 | 89,155 | 85,159 | 1.103 | 1.154 |
| fir_n128 | 121,898 | 126,546 | 107,831 | 0.963 | 1.130 |
| rfft512 | 25,422 | 23,775 | 23,713 | 1.069 | 1.072 |
| dct4_2048 | 228,987 | 237,825 | 221,788 | 0.963 | 1.032 |
| biquad_n1 | 136 | 132 | 132 | 1.030 | 1.030 |
| biquad_n128 | 3,079 | 3,134 | 3,038 | 0.982 | 1.013 |
| dct4_512 | 50,903 | 54,972 | 52,011 | 0.926 | 0.979 |

![Figure 7](figures/fig7_phase4_lms_fir.png)

*Figure 7. The two kernels analysed in phase 3, step by step (RTL cycles).*

| Step | lms_n128 | fir_n128 |
| --- | ---: | ---: |
| Baseline | 345,839 | 126,546 |
| + branch fixpoint | 345,840 | 122,480 |
| + scalar interleave 4 | 259,940 | 112,072 |
| + look-ahead 4 (final) | 231,411 | 107,831 |
| hand-scheduled | 295,351 | 121,898 |

![Figure 8](figures/fig8_phase4_unroll_knee.png)

*Figure 8. Integer kernels with the unroll factor honoured (C5): the knee is 4.*

| Unroll factor | (ref) | 1 | 2 | 4 | 8 | 16 | 32 |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| 13 kernels | 1.577 | 1.138 | 1.361 | **1.624** | 1.529 | 1.267 | 0.887 |
| team's sweep set (4) | 1.696 | 1.257 | 1.650 | **1.715** | 1.677 | 1.498 | 0.818 |

![Figure 9](figures/fig9_phase4_lookahead.png)

*Figure 9. Packetizer look-ahead vs loop-model cycles per 16 taps (4 accumulators).*

| Look-ahead | 2 | 4 | 8 | 16 | 32 | 64 (default) |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| fir filter loop | 40 | **38** | 45 | 47 | 50 | 50 |
| lms filter loop | 41 | **41** | 43 | 49 | 49 | 49 |

On RTL: look-ahead 4 gives CMSIS 1.540 → 1.596 (5) and integer kernels 1.577 → 1.634.

![Figure 10](figures/fig10_phase4_integer.png)

*Figure 10. The 13 integer kernels, speedup over clang scalar: baseline vs final (geomean 1.579 → 1.634).*

| Kernel | Baseline | Final | Kernel | Baseline | Final |
| --- | ---: | ---: | --- | ---: | ---: |
| bitops | 2.685 | 2.820 | crc32 | 1.504 | 1.499 |
| sad | 2.470 | 2.706 | fir | 1.425 | 1.460 |
| sort | 2.285 | 2.285 | aes_sbox | 1.093 | 1.326 |
| iir | 2.125 | 2.106 | matmul | 1.173 | 1.195 |
| dot_product | 1.910 | 1.956 | strops | 1.182 | 1.184 |
| saxpy | 1.737 | 1.817 | conv2d | 1.050 | 1.084 |
| | | | binsearch | 1.040 | 1.022 |

### 6.4 Correctness of the final build

| Check | Result |
| --- | --- |
| All phase 4 options off | byte-identical to the pinned compiler (CMSIS 10/10, integer 13/13) |
| Bundle checker (C4 rule) | 0 unsafe bundles in all 24 final programs |
| RTL | CMSIS: 9 PASS + the known dct4_512 failure; integer checksums 13/13; overlap test 485/485 |
| Spike (sequential) = RTL | 24/24: every bundle formed gives the sequential result |
| Server Questa = Verilator | 24/24, down to the end time |
| Code size | CMSIS kernel functions +44% (the versioned loops); whole `.text` +12.5%, about the team's own hand-scheduled growth |

## 7. Corrections made along the way

| Earlier statement | Correction | Phase |
| --- | --- | --- |
| "The hint costs a cycle" (1.9) | An accepted hint is free. The 6 cycles included the taken-branch penalty | 3.3 |
| Contract: PC-reading/control flow allowed in lane 0 | Not allowed in any lane; checker and contract fixed | 3.4, 4 |
| The lms stalls need a latency model | Aliasing is the root cause; alias information before register allocation removes them | 4 |
| Alias information "in the packetizer" | Too late after register allocation (−0.1%) | 4 |
| Unroll knobs change nothing (cause unknown); team's knee 8 | Dead code; with the fix the knee is 4 | 4 |
| fir is bound by one FMA chain | After C2 there are two; the limit was packetizer load → use stalls | 4 |

## 8. Claims for a report, and their limits

Claims (RTL cycles on the `starbug` core, cross-checked on Questa):
1. The team's published hardware and compiler numbers reproduce exactly from the pinned sources: 30/30, 5/5, 10/10, 40/40. One option default is misdocumented.
2. With three compiler changes, all opt-in, the LLVM back end goes from 95.6% to 108.9% of the team's hand-scheduled performance (team-method geomean 1.402 → 1.596 on 5; 1.366 → 1.585 on 10). It is faster on 9 of 10 benchmarks.
3. The largest gain (+8.8%) comes from letting LLVM's existing runtime alias check run on a core without vector registers, not from a latency model.
4. The packetizer's 64-instruction look-ahead causes load → use stalls. Limiting it to 4 gives +3.6% (CMSIS) and +3.5% (integer).
5. All final programs are correct on RTL, Spike and Questa. With the options off, the output is byte-identical to the pinned compiler.

Limits:
- **Options chosen on the evaluation set**: N = 4 and look-ahead 4 come from runs on the same benchmarks. The integer kernels are only a partial hold-out.
- **FP rounding**: split sums change three SNR values; `-ffast-math` in the team's Makefile allows this, and all stay above threshold.
- **Code size**: CMSIS kernel code grows 44%.
- **One configuration**: branch prediction off, 64-byte line, one memory operation per bundle. The team-method numerator is GCC on another core; same-core and clang-scalar ratios are in [`phase4-summary.md`](../phase4-summary.md) §6.
- **The hand-scheduled reference breaks the any-lane PC rule** in 36 bundles; "faster than hand" compares with code that the stricter checker rejects.
- **dct4_512** fails SNR in every clang build (known, not a phase 4 effect).
- **Far from the limit** (upper-bound analysis, 2026-12-07, `experiments/2026-12-07-upper-bound/`): the same instructions ideally scheduled would give 2.460 (5), only the essential work 3.189; the final build gets 41% / 27% of that gain. Scheduling is the largest loss (31% of its cycles); the single memory port sets the ideal limit.

## 9. Open items, limits and alternatives

No further improvement work is planned (2026-12-07). The limits that remain, each with an alternative and a model estimate (no new runs; details in [`../limits-and-alternatives.md`](../limits-and-alternatives.md)):

| Limit | Alternative | Estimate (team-method geomean, 5; final = 1.596) |
| --- | --- | --- |
| No overlap across loop iterations (31% of cycles) | Modulo scheduling / latency-aware packetizer | ceiling 2.460 (bound (a)) |
| In-place calls fail the overlap check (dct4) | Accept source = destination | 1.646 (dct4 −13…−14%, optimistic) |
| biquad stages run one after another | Interleave the stages | biquad_n128 up to −35% |
| One memory operation per bundle (hardware) | Second load/store port + compiler support | ceiling 3.189 → 5.223 (bound (b)) |
| Branch prediction off in `starbug` (hardware config) | Enable the predictor | 1.650 (perfect prediction) |
| D$ misses (dct4_2048 23% of cycles) | Larger D$ / prefetch | 1.697 (no misses) |
| Line-crossing bundles after relaxation | Layout after linking | 1.610 |

Other open items:

- A latency-aware packetizer, to do per loop what the global look-ahead does now.
- Linker relaxation: 41 line-crossing bundles remain in dct4_2048 and rfft512.
- Why the vectorizer's cost model skips dct4/rfft loops that forced interleaving speeds up by 5–8%.
- `opt` aborts in the fork (the team's pass and option `starbug-vliw-bundle-layout` are registered twice).
- dct4_512 SNR (clang); traps inside a bundle (untested).
- From the upper-bound analysis: overlap across iterations in FFT loops; overlap check that accepts source = destination; interleaved biquad stages.

## 10. Where everything is

| What | Where |
| --- | --- |
| Limits and alternatives | [`../limits-and-alternatives.md`](../limits-and-alternatives.md) |
| Plan and status per task | [`plan.md`](../plan.md) |
| Phase summaries | [`phase1-summary.md`](../phase1-summary.md), [`phase2-summary.md`](../phase2-summary.md), [`phase3-summary.md`](../phase3-summary.md), [`phase4-summary.md`](../phase4-summary.md) |
| Experiment records | `experiments/<date>-<topic>/` (README, tools, logs) |
| Hardware fix | `hw/cvw` branch `starbug-verilator`, `patches/cvw/` |
| Compiler changes | `compiler/llvm-project` and `compiler/starbug-llvm`, branch `starbug-phase4`; `patches/llvm-project/0001–0003`, `patches/starbug-llvm/0001` |
| Figures | `notes/report/figures/`, regenerate with `python3 notes/report/make_figures.py` |
