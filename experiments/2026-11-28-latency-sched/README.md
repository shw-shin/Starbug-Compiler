# 2026-11-28: Latency-aware scheduling, no-code trial (plan 4.2, candidate 1)

English | [한국어](README.ko.md)

Question (from 3.3): LLVM's lms update loop takes 53 cycles per 8 taps against 41 for hand scheduling. Every tap goes through one register (`flw fa2`; `fmadd fa2`; `fsw fa2`), so each tap pays load→use, FMA→store and store→load stalls. The phase 3 candidate list blamed the missing latency model (`starbug-vliw` uses `NoSchedModel`). Before writing a scheduling model, we borrowed existing ones with `-mtune` to see if the loop changes.

**Reference** for this and later candidates: LLVM baseline (team Makefile + predict off, 2.9) **plus** `-mllvm -starbug-vliw-layout-branch-fixpoint=true` (candidate 3). The `ref` build is identical to candidate 3's `fix` build (disassembly 10/10), so its RTL numbers are reused. Core: `starbug` RTL (Verilator).

## 1. Borrowed scheduling models change nothing in the lms update loop

`tools/build.sh` builds the 10 CMSIS benchmarks with `ref` + `-mtune=X` (`-mcpu=starbug-vliw` stays, so the packetizer and layout pass still run). We tried four models: `rocket` (in-order), `sifive-7-series` and `andes-45-series` (dual-issue in-order), and `generic-ooo`. `-mtune` also replaces the tune features: `sifive-7-series` and `andes-45-series` keep the post-RA scheduler, while `rocket` and `generic-ooo` drop it.

- Every build: 0 unsafe bundles. On RTL, results and SNR are the same as `ref` (40/40).
- **lms update loop**, in all four: still one register `fa2` per tap. Only the loads of `w` (`pCoeffs`) are hoisted, and they were hoisted before too. The `x` (`pState`) load of the next tap stays after the previous tap's store (`logs/lms_update_loops.txt`).
- **Cycles** (`logs/tune_cycles.md`, ×ref):

| | rocket | sifive-7 | andes-45 | generic-ooo |
| --- | ---: | ---: | ---: | ---: |
| lms_n128 | 1.012 | 1.000 | 1.000 | 1.012 |
| fir_n128 | 0.999 | 0.968 | 0.965 | 1.066 |
| geomean team speedup (5) / (10), ref 1.416 / 1.376 | 1.377 / 1.344 | 1.396 / 1.343 | 1.420 / 1.360 | 1.334 / 1.296 |

None helps lms. The fir gains under sifive-7/andes-45 come with losses elsewhere (biquad, dct4, rfft2048), and the 10-benchmark geomean drops for every model. Not analysed further.

## 2. The blocker is aliasing, not latency

The next tap's `x` load cannot move above the previous tap's store to `w`, because the compiler cannot prove `pState` and `pCoeffs` are different arrays. In C they could overlap, so it must keep the order. Then any register allocator reuses one register per tap.

**Test** (diagnostic only, not a benchmark change): a copy of `arm_lms_f32.c` (`diag/arm_lms_f32_restrict.c`) moves the update loop into an inline helper with `restrict` pointer parameters. Nothing else changes. It was compiled with the `ref` flags, with **no** scheduling model.

- The update loop becomes software-pipelined by the existing pre-RA scheduler. It is unrolled to 16 taps, loads first into 16 different registers, then `fmadd`s, then the 16 stores, with 15 hints (`logs/lms_update_loops.txt`, `restrict`).
- RTL (`logs/restrict_rtl.tsv`): **lms_n128 345,840 → 272,151 (−21.3%)**, faster than hand scheduling (295,351; LLVM/hand 0.854 → 1.085). lms_n1 4,036 → 3,372. SNR the same (81 / 138 dB). 0 unsafe bundles.
- If only lms changed, the 5-benchmark geomean would go from 1.416 to about 1.486 (hand: 1.465).

## 3. The team's no-alias options do not reach it

These are the upper bound planned for candidate 2 (`logs/noalias_cycles.md`).

| Variant | lms_n128 | geomean (5) / (10) |
| --- | ---: | ---: |
| `ref` | 345,840 | 1.416 / 1.376 |
| `-starbug-vliw-assume-no-memory-alias=true` (packetizer may move loads above stores) | 345,521 (−0.1%) | 1.407 / 1.379 |
| same + `-starbug-vliw-enable-trace-scheduler=true` (team's pre-RA pass) | identical code | identical |

The packetizer runs after register allocation. By then the taps already share `fa2`, so register dependences stop the same reordering. The trace scheduler's pattern (load, load, arith, arith, store) does not match this loop. Both options are unsafe in general anyway: they assume no aliasing for every pointer. dct4 gains 2.5–2.8% from the packetizer option; biquad_n128 loses 6.1%. All results and SNR are the same as `ref`; 0 unsafe.

Two existing LLVM mechanisms that add a runtime overlap check were tried on the original source. Neither changed the loop: `-enable-loop-versioning-licm`, and interleaving with vector width 1 (`-force-vector-width=1 -force-vector-interleave=4`). The vectoriser gave no remark at all; this was not investigated.

## Conclusions

1. **Candidate 1 as stated does not help**: four existing scheduling models leave the lms update loop as it is, and lower the 10-benchmark geomean. A `starbug-vliw` scheduling model alone is not expected to change this loop either, since the alias order, not latency, fixes it.
2. **The 3.3 diagnosis is refined**: of the three causes named there (register reuse, no load-above-store motion, no latency model), the second causes the first. With alias information available **before register allocation**, the existing scheduler already removes the stalls. lms then beats hand scheduling by 8.5%.
3. **Candidate 2 must act before register allocation, not in the packetizer**. A packetizer-level alias rule cannot undo the register reuse (measured −0.1%). The semantics-preserving way is a runtime overlap check: run a no-alias copy of the loop when the arrays do not overlap. That is a new compiler change; it is not done here.

## Files

- `tools/build.sh` (variants `ref`, `noalias`, `noalias-trace`, any `-mtune` value), `tools/tune_table.py`, `tools/inner_loop.py`
- `diag/arm_lms_f32_restrict.c`: diagnostic source (not used by any benchmark build except `restrict`)
- `runlist.txt`, `runlist_noalias.txt`, `runlist_restrict.txt`
- `logs/`: `tune_cycles.md`, `noalias_cycles.md`, `restrict_rtl.tsv`, `lms_update_loops.txt`, `verify_*.log`
- Builds and RTL logs: `build/experiments/2026-11-28-latency-sched/` (not in git)

## Reproduce

```bash
source scripts/env.sh
E=experiments/2026-11-28-latency-sched
$E/tools/build.sh ref rocket sifive-7-series andes-45-series generic-ooo noalias noalias-trace
scripts/run_bench.sh $E/runlist.txt build/experiments/2026-11-28-latency-sched/rtl -j 8
python3 $E/tools/tune_table.py build/experiments/2026-11-28-latency-sched/rtl/summary.tsv rocket sifive-7-series andes-45-series generic-ooo
# restrict diagnostic: copy the embench tree, replace common/lib/src/FilteringFunctions/arm_lms_f32.c
# with diag/arm_lms_f32_restrict.c, build the two lms benchmarks with the ref flags, run runlist_restrict.txt
```
