# 2026-11-28: Closing validation gaps: integer kernels on RTL, unroll sweep, clang scalar baseline (plan 3.5)

English | [한국어](README.ko.md)

The team lists these as open (08-open-questions §1.2, §2.2; 03-compiler §6). Spike lockstep (§1.1) is out of scope (user decision 2026-11-28).

## Setup

- **`starbug_scalar` config**: the team flow needs a core identical to `starbug` except `STARBUG_SUPPORTED = 0` (`bench/README.md`). Our cvw has no such config; it was generated as the team describes, by copying `config/starbug/config.vh` to `config/deriv/starbug_scalar/config.vh` and flipping that one line (`diff`: one line). `config/deriv/` is cvw's git-ignored folder for generated configs, so the cvw tree stays clean. Verilator model built once by `scripts/run_bench.sh`.
- **Team runner**: `compiler/starbug-llvm/bench/run_bench.py` copied with `tools/` to `build/experiments/2026-11-28-validation-gaps/team/` (it writes its build next to itself) and run as is with `STARBUG_CC=build/llvm/bin/clang`, `--skip-sim`; simulation through our `run_bench.sh` (the team script calls Questa).

## 1. The 13 integer kernels (`compiler/starbug-llvm/bench`)

### Static numbers: the team's `results.json` is a layout-off build

| Our build | All 12 statistics equal to the team's `results.json` |
| --- | --- |
| pinned compiler, runner defaults | **0/13** (ours have 3–10% fewer bundled instructions) |
| same + `-starbug-vliw-bundle-layout=false` | **13/13** |

`results.json` was committed in `74e22ea`, one commit before the compiler bump to the layout-pass commit (`d343098`). So the team's static table is from the layout-blind compiler; the layout pass then removes some bundles (as in 3.1 (a)). Logs: `logs/static_vs_team_{default,layout_off}.txt`.

### RTL (new: the team never simulated these)

Team method (`run_bench.py`): `baseline` = clang scalar (no `-mcpu`) on `starbug_scalar`; `starbug` = `-mcpu=starbug-vliw` on `starbug`; `compat` = the same `starbug` ELF on `starbug_scalar`. Added: the layout-off build on `starbug`. All 52 runs end normally, and **the four checksums agree for every kernel**. Full table: `logs/int_table.md`.

| | geomean (13) | range |
| --- | ---: | --- |
| baseline / starbug (team's "speedup") | **1.579** | 1.040 (binsearch) – 2.685 (bitops) |
| compat / starbug (bundling alone, same bytes) | **1.468** | 1.042 (binsearch) – 3.144 (bitops) |
| baseline / starbug, layout off | 1.506 | 1.000 (conv2d) – 2.423 (bitops) |

- The layout pass helps on RTL here too: 1.506 → 1.579 geomean (it removes declined bundles).
- `sort` (2.285 vs baseline, 1.146 vs compat) gains mostly from code generation, not bundling; `crc32`, `dot_product`, `fir`, `iir`, `sad`, `saxpy` also gain more vs baseline than vs compat. `aes_sbox`, `bitops`, `conv2d`, `matmul`, `strops` show the reverse: the Starbug binary run scalar (compat: its hints execute as 1-cycle NOPs) is slower than plain clang, and bundling more than recovers it.
- Negative controls: `binsearch` (pointer chase) gains 1.04 as the team intended; `iir` reaches 2.125 vs baseline (1.778 vs compat) despite its loop-carried dependence; not analysed further.

## 2. Unroll sweep: the knob does not change the team's own sweep kernels

The team's `sweep.py --axis unroll` settings (kernels `dot_product`, `fir`, `bitops`, `matmul`; factor 1, 2, 4, 8, 16, 32; `-starbug-vliw-force-unroll=true`), built with the team's `compile_kernel`: **the disassembly is identical for all six factors in all four kernels**, including factor 1 (`logs/build_unroll_int.txt`, `tools/build_unroll_int.py`). These kernels have constant trip counts (e.g. `fir.c`: 32 taps, 512 samples), so the cause is not the one found for CMSIS in 3.2; why the knob has no effect was not investigated. Same code means same cycles, so no RTL runs. The team's "measured knee of 8" (03-compiler §6) cannot be reproduced with the pinned compiler on either suite.

## 3. CMSIS-DSP: clang scalar baseline and compat (team 08 §1.2)

`tools/build_clang_scalar.sh`: the 10 benchmarks with the same Makefile target and flags as the LLVM baseline, but `STARBUG_CPU=generic-rv32` and no Starbug `-mllvm` options (0 hints in all ELFs). Run on `starbug`; the LLVM baseline ELFs also on `starbug_scalar` (compat). Full table: `logs/cmsis_table.md`.

| geomean | 5 headline | 10 |
| --- | ---: | ---: |
| clang scalar vs GCC scalar (GCC cycles / clang cycles) | 0.953 | 1.000 |
| LLVM baseline vs GCC scalar, same core (2.9) | 1.638 | 1.583 |
| **LLVM baseline vs clang scalar**, same core | **1.719** | **1.584** |
| **compat / LLVM baseline** (bundling alone) | **1.309** | **1.300** |

- **The GCC baseline does not flatter the compiler**: clang scalar is as fast as GCC scalar on all 10 and 5% slower on the headline 5, so the speedup against clang is the same or higher. This answers the team's threat 06 §6.
- **About 1.31× of the speedup is the bundling mechanism**; the rest (1.719 / 1.309 ≈ 1.31 on the 5) is code generation for `-mcpu=starbug-vliw` (unrolling preferences, post-RA scheduling) that would help a scalar core too. Example: `fir_n128` clang scalar 299,574, Starbug binary run scalar (compat) 160,715, bundled 126,546.
- `biquad_n1` is slower bundled than clang scalar (132 vs 107).
- **`dct4_512` also fails its SNR check (114 dB) built with plain clang**, without any Starbug option. The failure is clang's code generation, not Starbug's, as the team says (02 §6.1). (Decision of 2026-11-28 stands: not investigated.)

## Conclusions

1. The team's integer-kernel static table is reproduced exactly (13/13, all fields) with the layout pass off; it predates the layout pass.
2. The 13 integer kernels run correctly on RTL (all checksums agree, 0 unsafe bundles): 1.58× over clang scalar, 1.47× from bundling alone.
3. The unroll knob changes no binary in either suite with the pinned compiler; the "knee of 8" is not reproducible.
4. Against a clang scalar baseline on the same core, the CMSIS speedup is 1.72× (5) / 1.58× (10), of which ~1.31× is bundling. dct4_512's SNR failure is a clang issue.

## Files

- `tools/compare_static.py`, `tools/int_table.py`, `tools/build_unroll_int.py`, `tools/build_clang_scalar.sh`, `tools/cmsis_table.py`
- `runlist_int.txt` (52 runs), `runlist_cmsis.txt` (20 runs)
- `logs/`: comparisons, tables, run logs
- Builds and RTL logs: `build/experiments/2026-11-28-validation-gaps/` (not in git); generated config `hw/cvw/config/deriv/starbug_scalar/` (git-ignored)

## Reproduce

```bash
source scripts/env.sh
E=experiments/2026-11-28-validation-gaps
mkdir -p build/experiments/2026-11-28-validation-gaps/team
cp -r compiler/starbug-llvm/bench compiler/starbug-llvm/tools build/experiments/2026-11-28-validation-gaps/team/
export STARBUG_CC=$STARBUG_LLVM/bin/clang
python3 build/experiments/2026-11-28-validation-gaps/team/bench/run_bench.py --skip-sim --backend-flags=-starbug-vliw-bundle-layout=false --out build/experiments/2026-11-28-validation-gaps/team/static_layout_off.json
mv build/experiments/2026-11-28-validation-gaps/team/bench/build build/experiments/2026-11-28-validation-gaps/team/bench/build_layout_off
python3 build/experiments/2026-11-28-validation-gaps/team/bench/run_bench.py --skip-sim --out build/experiments/2026-11-28-validation-gaps/team/static_default.json
python3 $E/tools/compare_static.py compiler/starbug-llvm/bench/results.json build/experiments/2026-11-28-validation-gaps/team/static_default.json
python3 $E/tools/compare_static.py compiler/starbug-llvm/bench/results.json build/experiments/2026-11-28-validation-gaps/team/static_layout_off.json
python3 $E/tools/build_unroll_int.py build/experiments/2026-11-28-validation-gaps/team/bench > build/experiments/2026-11-28-validation-gaps/runlist_unroll.txt 2> build/experiments/2026-11-28-validation-gaps/build_unroll_int.txt
$E/tools/build_clang_scalar.sh
scripts/run_bench.sh $E/runlist_int.txt build/experiments/2026-11-28-validation-gaps/verilator_int -j 8
scripts/run_bench.sh $E/runlist_cmsis.txt build/experiments/2026-11-28-validation-gaps/verilator_cmsis -j 8
python3 $E/tools/int_table.py build/experiments/2026-11-28-validation-gaps/verilator_int
python3 $E/tools/cmsis_table.py experiments/2026-11-28-coverage-ilp/results.md build/experiments/2026-11-28-validation-gaps/verilator_cmsis/summary.tsv
```

Needs `scripts/make_starbug_scalar.sh` (the `starbug_scalar` config) and the LLVM baseline ELFs of `2026-11-28-coverage-ilp` (`tools/build_baseline.sh`, used for compat). The patched `build/llvm` (`starbug-phase4`) can be used: with all new options off its output is byte-identical to the pinned compiler's.

Compare the two `compare_static.py` outputs with `logs/static_vs_team_{default,layout_off}.txt`, `build_unroll_int.txt` with `logs/build_unroll_int.txt`, and the two tables with `logs/int_table.md` and `logs/cmsis_table.md`; `build_clang_scalar.sh` rewrites `logs/build_clang_scalar.log` in place. The committed logs were made with `compiler/starbug-llvm` at `lock-base` (pinned checker); these steps check only LLVM output, but for an exact match run with `git -C compiler/starbug-llvm switch --detach lock-base` (back: `git -C compiler/starbug-llvm switch starbug-phase4`).
