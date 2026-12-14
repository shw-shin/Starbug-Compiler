# 2026-11-28: Why our LLVM numbers differ from the team's (plan 2.7)

English | [한국어](README.ko.md)

Question: in 2.6, GCC scalar and hand-scheduled matched the team's Questa numbers in 30/30 cases, but Starbug LLVM differed per benchmark by −2.5%…+6.5% (geomean 1.387 vs the team's 1.402). Same sources, same compiler commit (`4a1edc71c7c9`), same GCC build: why?

## Conclusion

**The team's headline LLVM numbers (V2, geomean 1.402×) come from the layout pass with conditional-branch size prediction turned off (`-mllvm -starbug-vliw-layout-predict-cond-branch=false`).** The pinned commit's default is on (`cl::init(true)`), and the team document (03-compiler §4.4) also says "default on". Turning off this one option makes all 5 team V2 numbers identical down to the cycle, and also the 5 numbers of the "layout on" column of the `-mno-relax` table.

| Setting (our build, Verilator) | fir_n128 | biquad_n128 | lms_n128 | dct4_512 | rfft512 | geomean × | equal to team |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | --- |
| team V2 (midterm headline) | 126,546 | 3,134 | 345,839 | 54,972 | 23,775 | 1.402 | |
| our default (predict on) | 134,769 | 3,192 | 350,448 | 54,077 | 23,192 | 1.387 | 0/5 |
| **ours, predict off** | **126,546** | **3,134** | **345,839** | **54,972** | **23,775** | **1.402** | **5/5** |
| team no-relax, layout on | 126,567 | 3,115 | 345,841 | 54,161 | 23,134 | | |
| **ours, no-relax + predict off** | **126,567** | **3,115** | **345,841** | **54,161** | **23,134** | | **5/5** |

Geomeans use the team method (scalar on rv32gc, same scalar values as 2.6). With predict off, the LLVM/hand ratio is also the team's 0.956.

## Step by step

| # | Experiment | Result | Meaning |
| --- | --- | --- | --- |
| 1 | Same object compiled 3 times (2.6) | byte-identical | deterministic in our environment |
| 2 | Layout pass off (`-starbug-vliw-bundle-layout=false`), 10 benchmarks | **10/10 equal to the team's V1 table** | everything before the layout pass (packetizer etc.) produces the same output as the team's; the difference arises only in the layout pass |
| 3 | Layout pass on + combinations of its options (predict, align) × (relax, no-relax) | predict off alone: team V2 5/5 and team no-relax-on 5/5; all other combinations 0/5 (the relax build with align off matches the team's no-relax-on value for fir alone, by chance) | the team's V2 measurement condition = predict off |
| 4 | `-mno-relax` also at compile time | same as link-only | the team doc's method (link flags only) is enough |

Data: `compare_team.md` (layout off/on and no-relax on/off columns against the team tables) and the `summary.tsv` files in `verilator/`, `verilator_options/`, `verilator_cc/`.

## Not explained

- **The team's §2.1 "`-mno-relax`, layout off" column** (fir 134,774, biquad 3,213, lms 361,975, dct4 54,601, rfft 24,048) matches none of our combinations. The layout pass is off in that setting, so the predict option cannot matter. Our same setting gives 126,564 / 3,232 / 354,277 / 55,186 / 23,708. The measurement condition of that column is unknown.
- **The team's 03-compiler §4.4 straddle table**: our predict-off build matches the team's "predict off" row for fir 5, biquad 0, lms 6. The team's "predict on" row (9, 6, 15) differs from our default build (5, 2, 11). dct4 and rfft were not compared because the docs do not say which functions were counted.

## Meaning

- The team's V2 numbers are reproduced from the pinned commit, but with predict off, not with the default the docs state.
- The pinned commit's default is slightly slower than the team's setting on the headline five (1.387× vs 1.402×). Per benchmark, predict on is faster on dct4 and rfft and slower on fir, biquad and lms, consistent with the team doc's (§4.4) "neither setting dominates".
- Phases 3–4 must state this option when fixing the LLVM baseline. **Decided in 2.9: the baseline is predict off** (`experiments/2026-11-28-coverage-ilp`). The fixed-point branch-size model the team calls "the highest-value remaining compiler work" is exactly what would replace this prediction.

## Method

- Builds: `tools/build_variants.sh` (10 benchmarks: layout off, no-relax on, no-relax off) and `tools/build_layout_options.sh` (headline five: predict/align combinations × relax/no-relax; `VARIANTS=` for the compile-time `-mno-relax` variants). All in copies of `embench_starbug` with the team's Makefiles as is, changing only `EXTRA` and `STARBUG_LINKFLAGS` (the method of the team's 07-reproduction §3–4).
- Runs: `scripts/run_bench.sh`. ELFs with the same file name exist in several variants, so at first logs overwrote each other and 9 runs ended abnormally → when file names collide, the runner now puts the differing part of the path into the run name (names unchanged when there is no collision). Rerun: all ended normally.
- Comparison: `tools/compare_team.py`.

## Reproduce

```bash
source scripts/env.sh
E=experiments/2026-11-28-llvm-diff
$E/tools/build_variants.sh
$E/tools/build_layout_options.sh
VARIANTS="cc_layout_off_norelax cc_predict_off_norelax" $E/tools/build_layout_options.sh
scripts/run_bench.sh $E/runlist.txt build/experiments/2026-11-28-llvm-diff/verilator -j 8
scripts/run_bench.sh $E/runlist_options.txt build/experiments/2026-11-28-llvm-diff/verilator_options -j 8
scripts/run_bench.sh $E/runlist_cc.txt build/experiments/2026-11-28-llvm-diff/verilator_cc -j 8
python3 $E/tools/compare_team.py build/experiments/2026-11-28-llvm-diff/verilator/summary.tsv experiments/2026-11-28-embench/verilator/summary.tsv > build/experiments/2026-11-28-llvm-diff/compare_team.md
```

The patched `build/llvm` (`starbug-phase4`) can be used: with all new options off its output is byte-identical to the pinned compiler's.

Compare the three `summary.tsv` files with the committed `verilator/`, `verilator_options/`, `verilator_cc/` ones (CCNT, result, SNR) and `compare_team.md` with the committed one. The default build (layout on) is read from the committed `experiments/2026-11-28-embench/verilator/summary.tsv`; the build scripts rewrite `logs/build_*.log` in place.
