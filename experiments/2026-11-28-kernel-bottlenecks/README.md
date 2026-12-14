# 2026-11-28: Where lms and fir lose cycles, hand-scheduled vs LLVM (plan 3.3)

English | [한국어](README.ko.md)

Questions (from 2.9 and 3.2):
1. Why does LLVM reach only 0.854 of hand-scheduled speed on `lms_n128` (345,839 vs 295,351 cycles)?
2. What limits `fir_n128` (LLVM 0.963 of hand)?
3. Why does a line-crossing bundle remain in the LLVM fir hot loop after the layout pass?

Builds: hand = `*_vliw_wally.elf` (2.4), LLVM = baseline (layout on, predict off, 2.9). Core: `starbug` RTL (Verilator), as in 2.x.

## Method

1. **Hot code** (`tools/hot_listing.py`): Spike PC histogram (the team profiler's `spike_histogram`) joined with the team checker's bundles; lists the hot instructions of a function with bundle and lane. Each kernel has its time in one or two loops of 8 taps per iteration. Spike counts 12,288 iterations = 3 kernel runs × 4,096; the RTL `CCNT` covers one run (128 samples × 256 taps / 8 = 4,096). Listings: `logs/{lms,fir}_{hand,llvm}_hot.txt`.
2. **Loop timing on RTL** (`loop_bench/`): each hot loop is copied **byte for byte** out of the benchmark ELF (`tools/extract_loop.py`, raw `.hword` data) to the **same offset in a 64 B line**, so its bundles and straddles are the original's; a wrapper sets the registers it reads and runs n iterations; cycles/iteration = (mcycle(72) − mcycle(8)) / 64 on `starbug`.
3. **Latency probes** in the same binary: dependent `fmadd.s` chain, independent `fmadd.s`, load-to-use, stores, store-then-load, `fmadd`-then-store.
4. **Model** (`tools/loop_model.py`): an in-order issue model with the measured rules (below), applied to each hot listing, to say where every cycle goes.

## Results

### Measured timing rules (`starbug` RTL, `logs/rtl_starbug_loop_bench.txt`)

| Probe (8 ops + `addi` + `bnez`) | cycles/iter | Rule |
| --- | ---: | --- |
| 8 independent `fmadd.s` | 12 | 1 per instruction + **2 for the taken back-edge** (no branch prediction) |
| 8 dependent `fmadd.s` | 19 | **FP result → use: 2 cycles** (1 stall each) |
| 8 × (`flw`; `fmadd` using it) | 28 | **load → use: 2 cycles** |
| 8 `fsw` / 8 `flw` | 12 / 12 | a store or load costs 1 like any instruction |
| 8 × (`fsw`; independent `flw`) | 28 | **a load right after a store waits 1 cycle** |
| 8 × (`fmadd`; `fsw` of it) | 28 | FP result → store data: 2 cycles |

With these, earlier probes also fit exactly if **an accepted bundle's hint costs nothing**: 1.9 `back_to_back` = 2 bundles + `addi` + `bnez` + 2 = 6; 3.4 `add_l0` = 1 bundle + 2 + 2 = 5, `add_scalar` = 6 + 2 = 8. The fetch unit takes the hint and its members in one fetch (`ifu.sv`, PC advances by `BundleBytesF`). **This corrects 1.9**, which read the 6 cycles as "the hint itself costs a cycle"; the correction is now noted in the 1.9 README, the phase 1 report, `plan.md` and the handoff. A *declined* (line-crossing) bundle's hint does run as a 1-cycle NOP, as the layout pass assumes.

### The hot loops (cycles per iteration = 8 taps)

| Loop | Build | Memory ops | Issue groups | Stalls (model) | Model | **RTL** |
| --- | --- | ---: | ---: | ---: | ---: | ---: |
| lms filter (A) | hand | 16 ld | 23 | 5 | 30 | **30** |
| | LLVM | 16 ld | 20 | 7 | 29 | **30** |
| lms update (B) | hand | 16 ld + 8 st | 26 | 10 | 38 | **41** |
| | LLVM | 16 ld + 8 st | 29 | 22 | 53 | **53** |
| fir | hand | 16 ld | 20 | 6 | 28 | **29** |
| | LLVM | 16 ld | 21 | 7 | 30 | **30** |

Issue groups = accepted bundles + scalar instructions (+ 1 NOP per declined bundle); model = groups + stalls + 2 (back-edge). The model is within 1 cycle except the hand lms update loop (3 cycles under; not resolved).

**Check against the benchmarks**: lms A + B = 71 (hand) and 83 (LLVM) vs `CCNT`/4,096 = 72.1 and 84.4; fir 29 / 30 vs 29.8 / 30.9. The extracted loops account for the kernels' time; the rest is per-sample code outside them.

## Answers

### 1. lms: the whole gap is the update loop, and it is stalls

- The filter loop (A), which carries the long `fmadd` dependence chain, is **identical**: 30 = 30.
- The update loop (B) costs **41 (hand) vs 53 (LLVM)**: 12 cycles × 4,096 = 49,152 of the 50,488-cycle difference (97%).
- In LLVM's loop B, every tap goes through **one register, `fa2`**: `flw fa2 ← x`; `fmadd fa2, fa3, fa2, w`; `fsw fa2 → w`; next tap `flw fa2 …`. Each tap pays load→use (1), `fmadd`→store (1) and store→load (1): **22 stall cycles per iteration vs 10** for hand, which loads several taps ahead and stores results while later `fmadd`s run (software pipelining by hand). LLVM also forms 3 more issue groups.
- Why the compiler produces this (from 3.2): the packetizer runs **after register allocation**, which already serialised the taps through `fa2` (WAR/WAW forbid hoisting the next load); a load may **never move above a store** without the off-by-default no-alias option, although `x` and `w` are different arrays; and there is **no latency model** (`NoSchedModel`), so nothing tries to separate a producer from its consumer.
- The team's explanation (06-threats §4: "no modulo scheduling, and `lms` has … a longer dependence chain") does not match where the cycles are: the dependence-chain loop is equal, the gap is load/FMA/store stalls in the update loop. Modulo scheduling would fix it, but so might latency-aware scheduling before register allocation, or alias information in the packetizer (phase 4 candidates, not tried).

### 2. fir: both builds hit the same structural limits

- 16 loads per iteration through the single LSU set a floor of 16 + 2 = 18 cycles; both builds take ~30. The extra cycles are the **single-accumulator `fmadd` chain** (CMSIS source keeps one sum; each `fmadd` waits 2 cycles for the previous) and one **declined straddling bundle** in each build's loop (hint NOP + scalar members).
- Hand and LLVM share these; the 1-cycle difference is grouping. Getting past ~30 needs more than one accumulator (allowed under the Makefile's `-ffast-math`, but changes the FP summation order), which neither build does.
- The same holds for the lms filter loop (A).

### 3. The straddle left in LLVM's fir loop comes from the branch-size model

`-starbug-vliw-bundle-layout-verbose=1` gives the pass's predicted hint offsets in `arm_fir_f32`. They match the linked offsets up to `0x9c`, then are 2, 4 and later 6 bytes high. The **object file's offsets equal the linked ones**, so linker relaxation plays no part here. The first drift is a `beqz a0` at `0xa4` emitted as 2-byte `c.beqz` while the pass (predict off) counted 4 bytes. The hot-loop hint is predicted at `0x1c0` (start of a line) but sits at `0x1be` (last 2 bytes of a line) and is declined. This is the unresolved part the team names (03-compiler §4.4); their proposed fixed-point branch-distance model is the fix.

## Phase 4 candidates from this analysis (not done)

| Candidate | Target | Expected effect |
| --- | --- | --- |
| Latency-aware scheduling before register allocation (a scheduling model for `starbug-vliw`) | lms update loop: stalls 22 → ~10 | up to 12 cycles/iter of lms B (lms ≈ 0.85 → ~1.0 of hand) |
| Alias information in the packetizer (or the existing `assume-no-memory-alias`, with a correctness check) | loads above stores | part of the same |
| Fixed-point branch-size model in the layout pass (team's proposal) | declined bundle in fir loop | ~2 cycles/iter of fir |
| Several accumulators under `-ffast-math` | fir, lms A | beyond hand-scheduled, changes FP rounding |

## Files

- `tools/hot_listing.py`, `tools/extract_loop.py`, `tools/loop_model.py`
- `loop_bench/` (wrappers `loop_bench.S`, extracted loops `frag_*.s`, harness), `runlist.txt`
- `logs/`: hot listings, Spike and RTL loop-bench output
- RTL logs and Spike histograms: `build/experiments/2026-11-28-kernel-bottlenecks/` (not in git)

## Reproduce

**Run first**: `2026-11-28-embench` (hand ELFs in `C/embench_starbug`) and `2026-11-28-coverage-ilp` (LLVM ELFs in `predict_off/embench_starbug`). The hot listings read their outputs under `build/experiments/`.

```bash
source scripts/env.sh
E=experiments/2026-11-28-kernel-bottlenecks
L=build/experiments/2026-11-28-coverage-ilp/predict_off/embench_starbug   # LLVM baseline: 2026-11-28-coverage-ilp tools/build_baseline.sh
H=build/experiments/2026-11-28-embench/C/embench_starbug                  # hand-scheduled: 2026-11-28-embench tools/build.sh
for k in lms fir; do b=${k}_f32_taps256_n128
  python3 $E/tools/hot_listing.py $L/$b/${b}_starbug.elf    arm_${k}_f32 --min-frac 0.2 > $E/logs/${k}_llvm_hot.txt
  python3 $E/tools/hot_listing.py $H/$b/${b}_vliw_wally.elf arm_${k}_f32 --min-frac 0.2 > $E/logs/${k}_hand_hot.txt
done
make -C $E/loop_bench all dump
spike --isa=rv32gc $E/loop_bench/loop_bench.elf > $E/logs/spike_loop_bench.log
scripts/run_bench.sh $E/runlist.txt build/experiments/2026-11-28-kernel-bottlenecks/verilator -j 1
grep -E 'loop bench|cycles\(|summary' build/experiments/2026-11-28-kernel-bottlenecks/verilator/starbug__loop_bench.log   # = logs/rtl_starbug_loop_bench.txt
python3 $E/tools/loop_model.py $E/logs/lms_llvm_hot.txt --range 800015d0 8000163c
```
