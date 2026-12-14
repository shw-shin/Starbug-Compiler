# Phase 4 summary: improvements

English | [한국어](phase4-summary.ko.md)

Written: 2026-11-29 · Status: **complete**. Per-task status: the phase 4 rows of [`plan.md`](plan.md). Records: `experiments/2026-11-28-{checker-pc-rule,branch-fixpoint,latency-sched,alias-versioning,unroll-knobs}/`, `experiments/2026-11-29-{multi-accumulator,phase4-verify,phase4-perf}/`. Earlier phases: [`phase1-summary.md`](phase1-summary.md), [`phase2-summary.md`](phase2-summary.md), [`phase3-summary.md`](phase3-summary.md).

This summary is written to be reused in a report. Each section states the question, the evidence, the method, the change, the verification and the numbers. Negative results are included. §9 lists the claims in citable form, with their limits.

## 1. Bottom line

- **The final compiler build beats the team's hand-scheduled code.** On the team's 5 headline CMSIS-DSP benchmarks, the team-method geomean speedup goes from 1.402 (phase 2 baseline) to **1.596**; hand scheduling is 1.465. LLVM/hand goes from 0.956 to **1.089** (5) and from 0.974 to **1.129** (10). LLVM is faster than hand scheduling on 9 of 10 benchmarks.
- **Three changes make the difference**, measured step by step on the 5:
  - branch-size fixed point in the layout pass: +1.0%;
  - alias information before register allocation through LLVM's runtime alias check: **+8.8%**;
  - a shorter packetizer look-ahead: +3.6%.
  The 13 integer kernels go from 1.579 to 1.634, with checksums correct at every step.
- **All correct, and confirmed on the team's simulator.** 0 unsafe bundles under a stricter checker. Spike = RTL on all 24 final programs. Server Questa = Verilator 24/24, down to the end time. With every new option off, the compiler reproduces the pinned output byte for byte.
- **Two phase 3 hypotheses were wrong or incomplete, and phase 4 says why**:
  - The lms stalls are caused by aliasing, not by the missing latency model. Borrowed scheduling models change nothing; a `restrict` diagnostic removes the stalls.
  - The unroll knobs do nothing because the loop unroller discards the count the target sets. With the count honoured, the integer-kernel knee is 4, not the team's 8.
- **Cost**: the CMSIS kernel functions grow by 44% (whole `.text` +12.5%), from the loop copies made for the runtime alias check.

## 2. Setup

### 2.1 What is compared

| Name | Definition | Source |
| --- | --- | --- |
| LLVM baseline | team Makefile flags + `-mllvm -starbug-vliw-layout-predict-cond-branch=false` (reproduces the team's V2 table exactly; user decision in 2.9) | 2.9 |
| Final build | baseline + `-starbug-vliw-layout-branch-fixpoint=true` + `-starbug-vliw-scalar-interleave=4` + `-starbug-vliw-packetizer-lookahead=4` (user decision 2026-11-29) | 4.3 |
| Hand-scheduled | the team's `*_vliw_wally` binaries (assembly kernels) | 2.4/2.6 |
| GCC scalar | team's `*_scalar_wally` (GCC 14.2, rv32gc) on `rv32gc` and on `starbug` | 2.6, 2.9 |
| clang scalar | same Makefile, `generic-rv32`, no Starbug options (0 hints) | 3.5 |
| Integer kernels | team `bench/run_bench.py`: `baseline` = clang scalar on `starbug_scalar`, `starbug` = `-mcpu=starbug-vliw` on `starbug` | 3.5 |

The reference moved during phase 4, each time by user decision:
- after candidate 3: baseline + branch fixpoint;
- after candidate 2: + scalar interleave 4;
- after candidate 6: + look-ahead 4 = final.

Every intermediate build is identical, in its full disassembly, to the next step's build with that step's option off, so the steps add up exactly.

### 2.2 Speedup definitions (unchanged from phases 2–3)

- **team method** = GCC scalar cycles on `rv32gc` / cycles on `starbug` (the team's headline metric);
- **same core** = GCC scalar on `starbug` / cycles;
- **vs clang scalar** = clang scalar on `starbug` / cycles;
- **LLVM / hand** = hand-scheduled cycles / LLVM cycles (> 1: LLVM faster);
- integer kernels: clang scalar on `starbug_scalar` / cycles (team definition).

Geomeans are over the team's 5 headline benchmarks (biquad_n128, dct4_512, fir_n128, lms_n128, rfft512) and over all 10.

### 2.3 How it was measured

- **Cycles**: `CCNT` from RTL simulation of the `starbug` config (Verilator 5.036, cvw branch `starbug-verilator`), one run per ELF. Runs are deterministic (2.6), and Verilator = Questa (2.8, 4.3).
- **Correctness**:
  - CMSIS: SNR against the golden output (threshold per benchmark).
  - Integer kernels: checksum against clang scalar.
  - Bundles: the team checker with the candidate-4 rule.
  - From candidate 2 on: an overlapping-pointer test.
- **Loop analysis**: the 3.3 in-order model with RTL-measured rules:
  - an accepted bundle costs 1 cycle and its hint is free;
  - load → use and FP → use take 2 cycles;
  - a load right after a store waits +1;
  - the taken back-edge costs +2.
- **Compiler**: `compiler/llvm-project` local branch `starbug-phase4` on top of the pinned `4a1edc71c7c9`. Built into `build/llvm` (Release, clang + RISC-V). Each change is backed up as a patch in `patches/llvm-project/`.

## 3. Plan 4.1: choosing and ordering the candidates

The six candidates came from the phase 3 evidence ([`phase3-summary.md`](phase3-summary.md) §6). The user chose the order 4 → 3 → 1 → 2 → 5 → 6 (2026-11-28): small, clearly verifiable items first, then the lms bottleneck, then the open questions.

| # | Candidate (as stated before phase 4) | Phase 3 evidence | Outcome |
| --- | --- | --- | --- |
| 4 | Checker rule: PC-reading and control-flow instructions in any lane | 3.4: all lanes see the hint address as PC | done (tooling) |
| 3 | Fixed-point branch-size model in the layout pass | 3.3: fir hot-loop straddle from a mis-sized `c.beqz` | done, +1.0% |
| 1 | Latency-aware scheduling (no-code trial first) | 3.3: lms update loop 53 vs 41 cycles | **negative**; cause is aliasing |
| 2 | Alias information (planned in the packetizer) | 3.2, 3.3 | **redefined** (before RA); +8.8% |
| 5 | Why the unroll knobs do nothing | 3.1 (c), 3.5 | cause found; knee 4, not 8 |
| 6 | Several accumulators under `-ffast-math` | 3.3: single FMA chain | small (+1.1%); led to look-ahead, +3.6% |

Common verification for each: 10 CMSIS + 13 integer kernels on RTL, 0 unsafe bundles, cycles against the reference. Decisions made by the user along the way:
- LLVM rebuilds allowed;
- candidate 2: LLVM machinery first, own pass only if needed;
- the reference after candidates 3, 2 and 6.

## 4. Plan 4.2: the six candidates

### 4.1 Candidate 4: checker rule for PC and control flow in any lane

`experiments/2026-11-28-checker-pc-rule/`

- **Problem**: 3.4 showed on RTL that every lane of an accepted bundle sees the hint's address as PC:
  - lane-0 `auipc` is off by 2 bytes;
  - a taken branch or `jal` in lane 0 lands 2 bytes early, and the rest of the bundle still executes.
  The team's contract and checker allowed these in lane 0.
- **Change** (`compiler/starbug-llvm` branch `starbug-phase4`, `13f545f`; patch `patches/starbug-llvm/0001`):
  - `starbug_isa.py`: new class set `PC_SENSITIVE`;
  - `starbug_bundle_check.py`: such members are errors in lane 0 too;
  - three new self-test cases;
  - `HARDWARE_CONTRACT.md` §3.2 with the probe table.
- **Verification**:
  - Self-test 10/10; the pinned checker misses the 3 new cases.
  - On 42 ELFs, new unsafe = old unsafe ∪ the 3.4 scan, with 0 mismatches.
- **Result**:
  - Hand-scheduled CMSIS: unsafe bundles 6 → **36** (fir 6, dct4 8 new, biquad 1). They pass on RTL only because of their layout.
  - Every LLVM ELF: 0. The packetizer never bundles these instructions.
  - No binary changes. Consequence: the hand-scheduled fir/biquad binaries now fail `make verify` on this branch (intended).

### 4.2 Candidate 3: fixed-point branch sizes in the layout pass

`experiments/2026-11-28-branch-fixpoint/`

- **Problem**: the layout pass places hints so that bundles do not cross a 64-byte I-cache line (a crossing bundle is declined and runs scalar). It predicts code size with "branch = 2 or 4 bytes" set globally by the predict option. The fir hot loop's `beqz` became a 2-byte `c.beqz` while the pass counted 4, so the hot-loop hint landed 2 bytes off and its bundle was declined (3.3). The team named a fixed-point model as the fix.
- **Change**: `llvm-project` `6c48c382d112` (patch 0001), `StarbugVLIWBundleLayout.cpp`, option `-starbug-vliw-layout-branch-fixpoint` (default off). Before each repair round, every compressible branch is sized like the assembler does:
  - `c.beqz`/`c.bnez` reach −256..+254, `c.j` reaches −2048..+2046;
  - start all short, grow the out-of-range ones to 4 bytes, repeat until stable.
- **Verification**:
  - Option off = 2.9 binaries 10/10.
  - Predicted hint offsets now match the object files in every function (before: 10 of 29 wrong per benchmark).
  - 0 unsafe; SNR unchanged; integer kernels unchanged (all their branches are in range).
- **Result**:
  - Kernel straddles: fir 5 → 0, lms 6 → 0; dct4_2048 47 → 41, rfft512 53 → 41.
  - fir_n128 −3.2%; geomean 1.402 → **1.416** (5), 1.366 → 1.376 (10).
  - It beats both predict settings (the pinned default gave 1.387), so that trade-off disappears.
- **Left**: the remaining straddles come from linker relaxation of calls (`auipc`+`jalr` → `jal`), which the pass cannot see. fir gains ~1 cycle per iteration against the ~2 estimated in 3.3; not analysed.

### 4.3 Candidate 1: latency-aware scheduling (negative result)

`experiments/2026-11-28-latency-sched/`

- **Question**: 3.3 attributed the lms gap (update loop 53 vs 41 cycles per 8 taps) to the single register reused per tap. Its listed causes were register reuse, loads never moving above stores, and no latency model (`starbug-vliw` uses `NoSchedModel`).
- **No-code trial**: four existing scheduling models were borrowed with `-mtune=rocket | sifive-7-series | andes-45-series | generic-ooo`. The packetizer and layout pass still run under `-mcpu=starbug-vliw`.
  - **No effect on lms**: the update loop still uses `fa2` for every tap, and lms_n128 changes by 0.0 to +1.2%.
  - The 10-benchmark geomean drops for every model (1.376 → 1.296–1.360).
- **Diagnosis**: the next tap's `x` load cannot move above the previous tap's store to `w`, because `pState` and `pCoeffs` may alias in C. A diagnostic copy of `arm_lms_f32.c` puts the update loop in an inline helper with `restrict` parameters. Compiled with no scheduling model:
  - the existing pre-RA scheduler pipelines the loop (16 loads into 16 registers, then the FMAs, then the 16 stores);
  - lms_n128 345,840 → **272,151 (−21.3%)**, faster than hand (295,351).
- **The team's no-alias options do not reach it**:
  - `-starbug-vliw-assume-no-memory-alias` (packetizer): −0.1%;
  - `-starbug-vliw-enable-trace-scheduler`: identical code.
  Both act after register allocation, when the taps already share one register.
- **Conclusion**: the latency model was not the lever; alias information **before register allocation** is. Candidate 2 was redefined accordingly. This refines the 3.3 diagnosis (§8).

### 4.4 Candidate 2: alias information before register allocation

`experiments/2026-11-28-alias-versioning/`

- **User decision**: (A) first try LLVM's existing machinery, (B) write a loop-versioning pass only if A fails. **A was enough.**
- **Why LLVM's runtime alias check never ran**:
  1. The loop vectorizer can version a loop: check at run time that the arrays do not overlap, then run a copy marked no-alias. On Starbug it never starts. There are no vector registers, and `RISCVTTIImpl::getMaxInterleaveFactor` returns 1 for scalar loops, so `LoopVectorizePass::runImpl` returns at once, without any remark.
  2. Even when allowed, `selectInterleaveCount` refuses scalar interleaving that needs runtime checks ("leave this to the unroller").
- **Change** (`llvm-project` `e5541f7f1fba`, patch 0002):
  - option `-starbug-vliw-scalar-interleave=N` (default off): Starbug's maximum interleave factor for scalar loops;
  - new TTI hook `enableScalarInterleavingWithRuntimeChecks()`, default false for every target, true for Starbug when the option is on; one condition in `LoopVectorize.cpp` uses it;
  - clang test `starbug-scalar-interleave.c`.
- **Correctness**:
  - Option off = reference 10/10. 0 unsafe in 100 CMSIS + 26 integer builds.
  - New overlap test (`alias_test`, 485 cases), compared with `optnone` references:
    - `pb[i] += w*px[i]` (int32 and float) and a copy loop, with pointer shifts −9…16 and lengths 0…64;
    - the real `arm_lms_f32` with coefficients inside the state buffer.
    It passes on RTL in all variants. A negative control declaring the arrays `restrict` (false here) fails 35 cases, so the test can catch a wrong reordering.
  - Integer checksums 13/13.
- **Result** (N = 4, cost model decides per loop):
  - lms_n128 −24.8% (259,940; faster than hand); fir_n128 −8.5%;
  - geomean 1.416 → **1.540** (5), 1.376 → 1.534 (10); integer kernels 1.579 → 1.577.
  - The update loop has the `restrict` shape.
  - With FP reassociation off (`-fno-associative-math`), the alias effect alone is 1.420 → 1.499. The rest is the vectorizer splitting sums into two accumulators.
  - N = 2 / 4 / 8: 1.531 / 1.540 / 1.540.
  - Forcing every loop (`-force-vector-interleave=4`) gives 1.596, but mixed integer results (conv2d −40%, sad +12%). Not adopted.
- **Side finding**: `opt` in this fork aborts at start-up, because the team's pass name and option `starbug-vliw-bundle-layout` are registered twice. Pre-existing; no `opt`-based LLVM test can run, so the new tests are clang tests.

### 4.5 Candidate 5: why the unroll knobs do nothing

`experiments/2026-11-28-unroll-knobs/`

- **Problem**: in 3.1 and 3.5, `-starbug-vliw-unroll-factor`, `-max-unroll` and `-force-unroll` changed no binary, in CMSIS and in the team's own sweep kernels. So the team's "measured knee of 8" was not reproducible.
- **Cause** (read in `RISCVTargetTransformInfo.cpp` and `LoopUnrollPass.cpp`, then checked knob by knob on 4 kernels):
  - For loops with a constant trip count, the TTI sets `UP.Count = factor` and `UP.Force`, but `computeUnrollCount()` sets `UP.Count = 0` before choosing a count.
  - `DefaultUnrollRuntimeCount = factor` is set only for constant-trip loops, where it is never read.
  - `max-unroll` only raises limits that are already larger.
  - The two threshold knobs work.
  - Loops with run-time trip counts (all CMSIS kernels) are excluded by the team on purpose. The code comment cites wrong code on some RV32 loops.
- **Change** (`llvm-project` `f7af93a25fd6`, patch 0003): option `-starbug-vliw-honor-unroll-factor` (default off). The TTI passes the count, and `computeUnrollCount()` honours a TTI count that comes with `UP.Force` like an unroll pragma, capped at the trip count. Clang test PASS. Off = reference (CMSIS 10/10, integer 13/13).
- **Result**:
  - CMSIS never changes (run-time trip counts).
  - Integer sweep, factors 1–32 (team's `sweep.py` factors), 91 RTL runs, checksums OK, 0 unsafe:

| Factor | ref | 1 | 2 | **4** | 8 | 16 | 32 |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| 13 kernels | 1.577 | 1.138 | 1.361 | **1.624** | 1.529 | 1.267 | 0.887 |
| team sweep set (4) | 1.696 | 1.257 | 1.650 | **1.715** | 1.677 | 1.498 | 0.818 |

  The knee is **4**, not 8; factors 16/32 fully unroll without a size check and lose badly. Not adopted into the reference (small, kernel-dependent, no CMSIS effect).

### 4.6 Candidate 6: several accumulators, and the packetizer look-ahead

`experiments/2026-11-29-multi-accumulator/`

- **Finding 1**: after candidate 2, the fir and lms 16-tap filter loops already have **two accumulators**, because the vectorizer interleaves the sum by 2. The cap comes from the upstream `-max-nested-scalar-reduction-interleave=2`. Two chains cover the 2-cycle FP latency, so 4 accumulators give only +1.1% (5) (fir −4.9%), and 8 no more.
- **Finding 2**: the 3.3 loop model shows where the cycles are.
  - Each 16-tap iteration has 32 loads, and one memory operation per bundle sets a floor of 34 cycles. The loops already have 35–38 issue groups, but 12–14 **load → use** stalls.
  - The listing shows the cause: the team's greedy packetizer looks up to 64 instructions ahead (`-starbug-vliw-packetizer-lookahead`, default 64) and pulls each `fmadd` into the bundle right after its load.
  - Borrowed `-mtune` models do not change this, so the pre-RA schedule does not decide the final order. `prefer-mac-overlap` and `prefer-lsu-anchored-packets` change nothing.
- **Look-ahead sweep** (model, fir / lms cycles per 16-tap iteration, with 4 accumulators): 64 → 50 / 49; 8 → 45 / 43; **4 → 38 / 41**; 2 → 40 / 41. Look-ahead 4 alone (2 accumulators): 48 / 48.
- **RTL**:

| | ref (after cand. 2) | look-ahead 4 | 4 acc. + look-ahead 4 |
| --- | ---: | ---: | ---: |
| CMSIS geomean (5) / (10) | 1.540 / 1.534 | 1.596 / 1.585 | 1.657 / 1.630 |
| integer (13) | 1.577 | 1.634 | 1.612 |

  The 4 accumulators make the integer `sad` 10% slower. The user chose look-ahead 4 only (better on both suites). No compiler change: both are existing options.

## 5. Plan 4.3: correctness of the final build

`experiments/2026-11-29-phase4-verify/`

| Check | Result |
| --- | --- |
| Final ELFs (10 CMSIS, 13 integer, overlap test) = the builds measured in 4.2 | 10/10, 13/13 (full disassembly) |
| **All phase-4 options off = pinned compiler output** | CMSIS = 2.9 binaries 10/10; integer starbug = 3.5 13/13; integer clang scalar = 3.5 13/13 |
| Bundle checker (candidate-4 rule) | 0 unsafe in 24 final + 23 regression ELFs |
| RTL (Verilator) | CMSIS 9 PASS + dct4_512 FAIL (114 dB < 118; fails in every build since 2.6, also with plain clang); integer checksums 13/13; overlap test 485/485 |
| **Spike (sequential ISA model) = RTL** | 24/24 (result, SNR, checksum): every bundle formed gives the sequential result |
| LLVM/clang unit tests; checker self-test | 3/3 PASS; all pass |
| **Server Questa = Verilator** (user, `<rice-server>`, Questa Sim-64 2023.2, team's original RTL) | 24/24 identical: result, CCNT, SNR, integer cycles/instret/checksum, end time |

SNR against the 2.9 baseline is unchanged on 7 benchmarks. It changes only where sums are split, which the Makefile's `-ffast-math` allows:
- fir_n128 129 → 137;
- fir_n1 134 → exact;
- lms_n1 138 → 132 (threshold 80).

## 6. Plan 4.4: performance

`experiments/2026-11-29-phase4-perf/` (`logs/tables.md` has every number)

### 6.1 CMSIS-DSP, step by step

| Build | team (5) | team (10) | same core (5) | same core (10) | vs clang (5) | vs clang (10) | LLVM/hand (5) | LLVM/hand (10) |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| baseline (2.9) | 1.402 | 1.366 | 1.638 | 1.583 | 1.719 | 1.584 | 0.956 | 0.974 |
| + branch fixpoint | 1.416 | 1.376 | 1.655 | 1.594 | 1.736 | 1.595 | 0.966 | 0.980 |
| + scalar interleave 4 | 1.540 | 1.534 | 1.801 | 1.778 | 1.889 | 1.779 | 1.051 | 1.093 |
| + look-ahead 4 = **final** | **1.596** | **1.585** | **1.866** | **1.837** | **1.958** | **1.838** | **1.089** | **1.129** |
| hand-scheduled | 1.465 | 1.404 | 1.713 | 1.626 | 1.797 | 1.627 | 1.000 | 1.000 |

### 6.2 CMSIS-DSP, per benchmark (RTL cycles)

| Benchmark | GCC scalar (rv32gc) | hand | baseline | final | final/baseline | hand/final |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| biquad_n1 | 126 | 136 | 132 | 132 | 1.000 | 1.030 |
| biquad_n128 (5) | 4,635 | 3,079 | 3,134 | 3,038 | 0.969 | 1.013 |
| dct4_2048 | 304,097 | 228,987 | 237,825 | 221,788 | 0.933 | 1.032 |
| dct4_512 (5) | 64,849 | 50,903 | 54,972 | 52,011 | 0.946 | 0.979 |
| fir_n1 | 3,660 | 2,123 | 2,179 | 1,625 | 0.746 | 1.306 |
| fir_n128 (5) | 233,653 | 121,898 | 126,546 | 107,831 | 0.852 | 1.130 |
| lms_n1 | 5,737 | 3,619 | 4,035 | 2,637 | 0.654 | 1.372 |
| lms_n128 (5) | 497,726 | 295,351 | 345,839 | 231,411 | 0.669 | 1.276 |
| rfft2048 | 128,281 | 98,300 | 89,155 | 85,159 | 0.955 | 1.154 |
| rfft512 (5) | 27,739 | 25,422 | 23,775 | 23,713 | 0.997 | 1.072 |

### 6.3 Integer kernels and code size

- **Integer kernels** (clang scalar / cycles): baseline 1.579 → fixpoint 1.579 → interleave 1.577 → **final 1.634**.
  - Best: aes_sbox −17.5%, sad −8.7%, bitops −4.8%. Worst: binsearch +1.8%.
  - Checksums equal at every step.
- **Code size**, baseline → final:
  - CMSIS `arm_*` functions 41,162 → 59,446 B (×1.444);
  - CMSIS whole `.text` 146,798 → 165,138 B (×1.125, +18,340 B; the team's hand-scheduled binaries were +19,898 B over GCC, 3.1 (b));
  - integer `.text` ×0.980.

## 7. Plan 4.5: this document

The phase 4 rows of `plan.md`, the handoff and the top-level README point here.

## 8. Corrections to earlier statements

| Earlier statement | Correction | Where |
| --- | --- | --- |
| 3.3 / phase 3 summary: the lms update loop needs latency-aware scheduling; register reuse, no load-above-store motion and no latency model are parallel causes | Aliasing is the root cause. It forbids load-above-store motion, which forces the register reuse. A latency model alone does not change the loop (four models tried). With alias information before RA, the existing scheduler removes the stalls | §4.3, §4.4 |
| Phase 3 §6: alias information "in the packetizer" | Too late after RA: −0.1%. It must act before RA | §4.3 |
| 3.1 (c), 3.5: the unroll knobs change nothing, cause unknown | The factor knobs are dead code (count reset by the unroller); with them honoured the knee is 4, not 8 | §4.5 |
| Phase 3 §6: fir is bound by one FMA chain; several accumulators would go beyond hand | After candidate 2 there are already two; the binding limit was packetizer load→use stalls | §4.6 |
| Team contract: PC-reading/control-flow instructions allowed in lane 0 | Not allowed in any lane; contract text and checker fixed | §4.1 |
| My candidate 2 and 6 records: "CMSIS all PASS" | dct4_512 fails in every build including the baseline; wording fixed (no number changed) | 4.3 |

## 9. For the report: citable claims and their limits

Claims (every number: RTL cycles, `starbug` core; cross-checked on Questa):
1. "With three compiler changes, the Starbug LLVM backend outperforms the team's hand-scheduled kernels: team-method geomean 1.596 vs 1.465 on the 5 headline CMSIS-DSP benchmarks (1.585 vs 1.404 on 10). It was 1.402 before (95.6% of hand); it is now 108.9%."
2. "The largest single gain (+8.8%) comes from letting LLVM's existing runtime alias check run on a core without vector registers. Scalar interleaving, guarded by a run-time overlap test, gives the pre-RA scheduler the no-alias information it needs. On lms this removes 25% of the cycles."
3. "A latency model is not what the compiler lacked. Four existing scheduling models change nothing, because aliasing, not latency, orders the accesses."
4. "The packetizer's 64-instruction greedy look-ahead creates load→use stalls. Limiting it to 4 gives +3.6% on CMSIS and +3.5% on the integer kernels."
5. "All changes are opt-in options. With them off, the compiler output is byte-identical to the pinned compiler. With them on, all 24 programs are correct on RTL, on Spike and on Questa."

Limits to state with them:
- **Options chosen on the evaluation set.** Look-ahead 4 and N = 4 were picked from runs on the same 10 CMSIS benchmarks. The integer kernels are a partial hold-out: look-ahead 4 was chosen from the CMSIS loop model and also helps them (+3.5%). No separate test set exists.
- **Rounding**: splitting sums changes FP rounding, which `-ffast-math` (team Makefile) allows. SNR stays above threshold, but three SNR values change.
- **Code size**: CMSIS kernel code grows 44%, from versioned loops.
- **One configuration**: `starbug` with branch prediction off, a 64-byte line and one memory operation per bundle. The team-method numerator is GCC on a different core (`rv32gc`); same-core and clang-scalar ratios are given too.
- **The hand-scheduled baseline is itself unsafe**: 36 bundles break the any-lane PC rule and pass only by layout (§4.1). "Faster than hand" compares with code that the stricter checker rejects.
- **Known failure**: dct4_512 fails SNR in every clang build, including plain clang (not investigated, by decision). It is not a phase-4 effect.
- **Headroom** (added 2026-12-07, [`../experiments/2026-12-07-upper-bound/`](../experiments/2026-12-07-upper-bound/README.md)): the final build is far from the limit. With its own instructions ideally scheduled it would reach 2.460 (5), with only essential work 3.189; it gets 41% / 27% of that gain. "Beats hand" is not "near optimal".
- The changes live on local branches and are not upstreamed. The vectorizer and unroller changes touch generic LLVM code, behind TTI hooks that default to the old behaviour.

## 10. Lessons about measurement

- **Try the cheap test before building.** The `-mtune` trial (minutes) and the `restrict` diagnostic (one source copy) showed that a scheduling model would not help. They also found the real cause before any compiler code was written.
- **When a knob changes nothing, read the code path for a silent exit.** Both the vectorizer (interleave factor 1 → return) and the unroller (count reset to 0) dropped settings without a remark.
- **Compare full disassembly, not one section.** `objcopy -j .text` saw only libc code, because functions live in `.text.*`. It called four different builds identical. Earlier identity checks were redone this way and held.
- **Give every new test a negative control.** The false-`restrict` build showed that the overlap test can fail.
- **If the reference fails too, suspect the test.** Two bugs in my overlap test (missing `memcmp`; `arm_lms_init_f32` argument order) showed up because the unmodified build also failed.
- **Separate effects with isolating flags.** `-fno-associative-math` split the alias gain from the split-sum gain.
- **Check "option off = previous output" after every change.** That is what lets the step table add up exactly.
- **Check summary words against known failures.** "All PASS" was wrong because of the long-known dct4_512 failure.

## 11. Open items

- **Latency-aware packetizer**: the look-ahead is a global knob that happens to suit these loops. A packetizer that keeps a load and its use 2 cycles apart per loop would be the proper form of candidate 1.
- **Linker relaxation**: 41 straddles remain in dct4_2048 and rfft512 kernels; the layout pass cannot see call shortening at link time.
- Why the vectorizer's cost model skips the dct4/rfft loops that forced interleaving speeds up (5–8%).
- An unroll factor capped by the size threshold (like `-unroll-count`), and the team's note on wrong code with runtime unrolling, were not tried.
- `opt` aborts in this fork (duplicate `starbug-vliw-bundle-layout` registration); a rename in the team pass would fix it.
- dct4_512 SNR failure (clang code generation; not investigated by decision).
- fir gained ~1 cycle per iteration from candidate 3, against ~2 estimated in 3.3; not analysed. Also open from phase 3: the hand-scheduled lms model gap (41 vs 38).
- Traps inside a bundle (`mepc`) are still untested (contract §3.2).
- Limits with alternatives and estimates: [`limits-and-alternatives.md`](limits-and-alternatives.md) (2026-12-07; no further improvement work planned).
- From the upper-bound analysis (2026-12-07): overlap across loop iterations in the FFT/streaming loops (31% of the final build's cycles are scheduling loss); let the runtime overlap check accept source = destination (in-place calls in `arm_dct4_f32` run the serial copy); interleave the biquad stages.

## 12. What was built

| Repository / place | Commit | Content | Option (default) |
| --- | --- | --- | --- |
| `compiler/starbug-llvm` `starbug-phase4` | `13f545f` | checker PC/control-flow rule in any lane, 3 self-test cases, contract §3.2 | — (tooling) |
| `compiler/llvm-project` `starbug-phase4` | `6c48c382d112` | layout pass fixed-point branch sizes | `-starbug-vliw-layout-branch-fixpoint` (off) |
| same | `e5541f7f1fba` | scalar interleaving with runtime alias checks (RISC-V TTI + TTI hook + one condition in `LoopVectorize.cpp`); clang test | `-starbug-vliw-scalar-interleave=N` (0) |
| same | `f7af93a25fd6` | honour the Starbug unroll factor (RISC-V TTI + `LoopUnrollPass.cpp`); clang test | `-starbug-vliw-honor-unroll-factor` (off) |
| existing options used | — | packetizer look-ahead; nested reduction interleave (upstream) | `-starbug-vliw-packetizer-lookahead` (64), `-max-nested-scalar-reduction-interleave` (2) |
| `patches/` | — | `starbug-llvm/0001`, `llvm-project/0001`–`0003` | |

Tools (in the experiment folders):
- `tools/compare_rules.py` (checker old vs new);
- `check_offsets(_obj).py` (layout offsets vs binary);
- `inner_loop.py`, `dis_to_listing.py` (loop extraction for the 3.3 model);
- `alias_test/` (overlap correctness test);
- `knob_check.sh` (unroll knobs);
- `build_final.sh`, `same_code.sh`, `spike_check.sh`, `compare_questa.py` (4.3);
- `collect.py`, `tables.py`, `size.py` (4.4);
- Questa package `build/questa-phase4/starbug-phase4-20261129.tar.gz`.

Workspace commits:
- candidates 4 / 3 / 1 / 2 / 5 / 6: `090afe2`, `f1cb06b`, `e891885`, `17b1ff7`, `3041dce`, `b6eeaa7`;
- 4.3: `3aaedcf`, `cd4fdb9`;
- 4.4: `d99b14c`.
