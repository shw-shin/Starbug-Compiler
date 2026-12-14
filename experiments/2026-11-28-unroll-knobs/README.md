# 2026-11-28: Why the unroll knobs change nothing, and the knee once they work (plan 4.2, candidate 5)

English | [한국어](README.ko.md)

3.1 and 3.5 found that `-starbug-vliw-unroll-factor`, `-starbug-vliw-max-unroll` and `-starbug-vliw-force-unroll` change no binary. That held for the 10 CMSIS benchmarks and for the team's own unroll-sweep kernels (factors 1–32). So the team's "measured knee of 8 (max 16)" (03-compiler §6) could not be reproduced. This task finds the cause, makes the factor work, and measures the knee.

**Reference** (new, user decision 2026-11-28): LLVM baseline + `-starbug-vliw-layout-branch-fixpoint=true` + `-starbug-vliw-scalar-interleave=4`. For the integer kernels, the team runner's defaults plus these two options. Core: `starbug` RTL (Verilator).

## 1. Cause

`RISCVTTIImpl::getUnrollingPreferences` handles Starbug only for loops with a **constant trip count**, a simple CFG and no calls. For those loops it sets:

| Knob | What the TTI sets | What the unroller does with it |
| --- | --- | --- |
| `force-unroll` + `unroll-factor` | `UP.Force = true`, `UP.Count = factor` | `computeUnrollCount()` sets `UP.Count = 0` before it chooses a count (only `-unroll-count` and pragmas come earlier). **Discarded.** |
| `unroll-factor` | `UP.DefaultUnrollRuntimeCount = factor` | Read only for loops with an unknown trip count, and those never get the setting. **Never read.** |
| `max-unroll` | `MaxCount`, `FullUnrollMaxCount` = max(current, N) | The defaults are already `UINT_MAX`. `MaxUpperBound` (used only without an exact trip count) and `MaxIterationsCountToAnalyze` (full-unroll cost analysis) rise. **No change in any kernel checked.** |
| `unroll-threshold`, `partial-unroll-threshold` | raise `Threshold` / `PartialThreshold` | used as normal: **these work** |

Loops whose trip count is known only at run time (all CMSIS kernels) get LLVM's defaults. The code says why: "Starbug's aggressive runtime unroll settings can produce wrong-code on some RV32 loops".

**Check** (`tools/knob_check.sh`, `logs/knob_check.txt`): the team runner's compile flags were applied to `fir`, `dot_product`, `matmul` and `bitops`. In all four kernels:
- `unroll-factor=1`, `unroll-factor=32`, `max-unroll=64` and `force-unroll=false` give the same disassembly as the default.
- The two threshold knobs and LLVM's own `-unroll-count=4` change it.

Example, `fir`: by default the 32-tap inner loop is fully unrolled and the 512-sample loop unrolled by 2. `partial-unroll-threshold=2000` makes it ×16.

## 2. Change (`compiler/llvm-project` `f7af93a25fd6`, backup `patches/llvm-project/0003-*`)

- New option `-starbug-vliw-honor-unroll-factor` (default off). Only when it is on does the TTI pass `UP.Count`.
- In `computeUnrollCount()`, a TTI count that comes with `UP.Force` is honoured like an unroll-count pragma. If the factor reaches the trip count, the loop is fully unrolled, with no size check, as a pragma would be. No other target sets `UP.Count`.
- Test `clang/test/CodeGen/RISCV/starbug-honor-unroll-factor.c`: a 64-iteration loop is fully unrolled by default and with the option off, ×4 / ×2 with factor 4 / 2, and fully unrolled again with `force-unroll=false`. PASS; the two earlier Starbug tests also PASS.
- Regression: with the option off, the reference binaries are identical (CMSIS 10/10, integer 13/13 against candidate 2's `ia4` builds). With the option on, **the CMSIS binaries do not change** for any factor (1, 4, 8, 16; 10/10 each). Their loops have run-time trip counts, and the team excluded those on purpose.

## 3. Unroll sweep on the integer kernels (RTL)

Team runner, 13 kernels, factors 1–32 (the team's `sweep.py` factors). Each build has `force-unroll=true` and the honour option on. All 91 runs: checksums equal clang scalar, 0 unsafe bundles. Full table: `logs/int_sweep.md`.

| Geomean speedup vs clang scalar | ref (no forced factor) | 1 | 2 | **4** | 8 | 16 | 32 |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| 13 kernels | 1.577 | 1.138 | 1.361 | **1.624** | 1.529 | 1.267 | 0.887 |
| team sweep set (dot_product, fir, bitops, matmul) | 1.696 | 1.257 | 1.650 | **1.715** | 1.677 | 1.498 | 0.818 |

- **The knee is 4, not 8**. On the team's own sweep set, 8 is 2% below 4. On all 13 kernels, 4 is the only factor above the reference (+3.0%).
- Per kernel the best factor differs:
  - conv2d: factor 4 is 0.60× of ref, factor 32 is 4.6×.
  - iir: best at 4 (0.77×).
  - dot_product, saxpy: best at 2–4.
  - bitops, matmul: best at 16.
  - binsearch, sort, strops: no change (their loops have run-time trip counts or calls).
- **Factor 1 is not "no change"**: it also stops the full unrolling that LLVM would do on its own (fir inner loop), so it is 28% slower overall.
- **Large factors hurt**: 16 and 32 often reach the trip count, and then the loop is fully unrolled without a size check (matmul ×5.0, conv2d ×4.6 slower at 32). That is the pragma semantics this change copies.

## Conclusions

1. **Cause**: the factor knobs were dead code. The unroller resets the count the target chooses, and the run-time count is set only where it is never read. The threshold knobs always worked. This explains 3.1 (c) and 3.5: no binary change.
2. With the factor honoured, **the knee on the team's own kernels is 4, not 8**, and only factor 4 beats the reference on the 13 integer kernels (+3.0%). The team's "knee of 8" is not reproduced. It may come from an earlier compiler state; this cannot be checked.
3. The CMSIS benchmarks cannot use this knob at all, by design (run-time trip counts). For them, candidate 2's interleaving already does the unrolling.
4. Not adopted into the reference: the gain is small and kernel-dependent, and it does not touch CMSIS.

## Remaining

- The pragma semantics (full unroll without a size check once the factor reaches the trip count) explain the 16/32 losses. Capping by the threshold, as `-unroll-count` does, was not tried.
- The team's runtime-loop "wrong code" note was not investigated.

## Files

- `tools/knob_check.sh` (knob-by-knob check), `tools/build_sweep.sh` (integer kernels, variants `ref`, `uN`), `tools/build_cmsis.sh` (CMSIS, `ref`, `uN`), `tools/int_table.py`
- `runlist_int.txt`
- `logs/`: `knob_check.txt`, `int_sweep.md`, `int_sweep_rtl.tsv`, `verify_*.log` (CMSIS)
- Builds and RTL logs: `build/experiments/2026-11-28-unroll-knobs/` (not in git)

## Reproduce

```bash
source scripts/env.sh
E=experiments/2026-11-28-unroll-knobs
$E/tools/knob_check.sh /tmp/knob_check > $E/logs/knob_check.txt
$E/tools/build_sweep.sh ref u1 u2 u4 u8 u16 u32
scripts/run_bench.sh $E/runlist_int.txt build/experiments/2026-11-28-unroll-knobs/rtl_int -j 8
python3 $E/tools/int_table.py build/experiments/2026-11-28-unroll-knobs/rtl_int u1 u2 u4 u8 u16 u32
$E/tools/build_cmsis.sh ref u1 u4 u8 u16
```
