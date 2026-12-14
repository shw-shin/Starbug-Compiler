# 2026-11-28: Reproducing the CMSIS-DSP benchmarks (plan 2.4–2.6, part of 2.7, 2.8)

English | [한국어](README.ko.md)

Goal: reproduce the midterm report's Starbug LLVM evaluation (CMSIS-DSP float32 kernels; geomean 1.402× over scalar, 1.465× hand-scheduled). Build the same benchmarks three ways (2.4), set up a Verilator runner (2.5), compute speedups from RTL `mcycle` (2.6) and compare with the team's numbers (2.7). Also prepare a server package to run them on Questa (2.8).

## Method

| Item | Details |
| --- | --- |
| RTL | `hw/cvw` `starbug-verilator` (`db201dcc6`); identical to the team's original down to cycles (1.10) |
| Compiler | `build/llvm` (`4a1edc71c7c9`, 2.1). GCC 14.2.0 (the same build that produced the team's `.S` files) |
| Sources | `hw/cvw/examples/C/embench_starbug` (10 benchmarks) + `examples/C/common`, copied to `build/experiments/2026-11-28-embench/C/` and built there (cvw tree untouched) |
| Build (2.4) | `tools/build.sh`: the team's top-level Makefile targets as is: `scalar-wally` (GCC -O3 `rv32imafc_zicsr`), `empty-wally`, `vliw-wally` (hand-scheduled `.S`), `starbug-compile` (clang -O3 `-mcpu=starbug-vliw` + the Makefile's default `-mllvm`: forced unroll, pipeliner and single hints off; layout pass on), `empty-starbug`. 50 ELFs in 49 s. Then `make verify` (static bundle check) |
| Measurement | The benchmark harness's own: `mcycle` around the kernel call (`start_trigger`/`stop_trigger`) → `CCNT = N`; SNR against the expected output → `TEST PASS/FAIL`. The same "kernel region" measurement as the team |
| Runs (2.5) | `scripts/run_bench.sh` (new shared tool): Verilator model built once per config (`wkdir/<config>_shared`), run per ELF with `+ElfFile`, `-j 8` in parallel. 80 runs in about 3 minutes |
| Run list | `runlist.txt` (80 runs): team method (scalar on rv32gc, VLIW on starbug) + same-core baseline (scalar and empty on starbug) + hand-scheduled ELF on rv32gc (to compare with the team CSV) |
| Analysis (2.6) | `tools/analyze.py` → `results_verilator.md` |

## Problems and fixes

| Problem | Fix |
| --- | --- |
| GNU objdump 2.44 **crashes while disassembling** some float tables (`.rodata.twiddleCoef_*`, `.rodata.Weights_512`) with `-D` (core dump). The testbench Makefile makes `.objdump` with `objdump -S -D`, so it fails for 12 dct4 and rfft ELFs | On failure: code sections with `-S -d`, then the other sections one at a time with `-D -j`, skipping only those that crash (`logs/objdump_fallback.log`). The `tohost` label the testbench uses to detect the end was checked present for all 50 |
| The `presentation_assets` folder was taken as a benchmark | Only folders with a `Makefile` count (same as the team's Makefile) |

## Results

Full tables: [`results_verilator.md`](results_verilator.md). All 80 runs ended normally.

### 1. GCC scalar and hand-scheduled match the team exactly

Against the team's `presentation_assets/benchmark_summary.csv` (Questa): **scalar (rv32gc) 10/10, hand-scheduled ELF on rv32gc 10/10, hand-scheduled on starbug 10/10 are identical down to cycles.** The hand-scheduled geomean (team method, 5 headline benchmarks) is **1.465**, the same as the team's.

### 2. Starbug LLVM is close to, but not the same as, the team's numbers

| | hand × (5) | LLVM × (5) | LLVM / hand (5) | hand × (10) | LLVM × (10) |
| --- | ---: | ---: | ---: | ---: | ---: |
| team, midterm (V2, layout pass on) | 1.465 | **1.402** | 0.956 | | |
| team, 02-results §3 (V1, no layout pass) | | | | 1.404 | 1.316 |
| ours, team method (scalar on rv32gc) | 1.465 | **1.387** | 0.946 | 1.404 | 1.346 |
| ours, same core (scalar on starbug) | 1.713 | 1.621 | 0.946 | 1.626 | 1.559 |

Per-benchmark LLVM cycles vs team V2: fir_n128 +6.5%, biquad_n128 +1.9%, lms_n128 +1.3% (slower); dct4_512 −1.6%, rfft512 −2.5% (faster). The geomean is within 1%.

Same sources, same compiler commit, same GCC build, yet the numbers differ. What was checked:
- The compiler output is deterministic (the fir kernel object compiled 3 times is byte-identical).
- The number of line-crossing bundles differs from the team document (03-compiler §4.4, default setting): fir 5 vs 9, biquad 2 vs 6, lms 11 vs 15, dct4 11 vs 27. So **the code placement itself differs**.
- Bundled instructions per kernel also differ from the team's ablation table (biquad 128 vs 144, fir 150 vs 161), but that table predates the layout pass, so it is not a strict comparison.

**Cause (found in 2.7, `experiments/2026-11-28-llvm-diff/`)**: not the link environment but a compiler option. The team's headline numbers come from the layout pass with branch-size prediction off (`-starbug-vliw-layout-predict-cond-branch=false`); built that way, all 5 team V2 numbers match down to the cycle (geomean 1.402). With the layout pass off, all 10 match the team's V1.

### 3. Correctness

SNR check: only dct4_512 LLVM FAILs (114 dB < threshold 118). The team document (02-results §1 footnote) also says clang builds miss dct4_512's SNR threshold in every configuration. GCC scalar and hand-scheduled all PASS.

Static check (`make verify`): **4 of 10 hand-scheduled binaries have illegal bundles** (dct4_2048 2, dct4_512 2, rfft2048 1, rfft512 1); **the 10 LLVM binaries have 0**. This matches the midterm report ("four of ten hand-scheduled, none of ten compiled"). The hand-scheduled binaries with illegal bundles still pass their SNR check on RTL.

### 4. The scalar baseline (as found in 1.9)

The team method measures scalar on rv32gc (branch prediction on) and VLIW on starbug (branch prediction off). The same scalar ELF is 3.6–30.6% slower on starbug (rfft 3.6%, fir/lms 26–31%) (fir_n128 233,653 → 299,437). So same-core speedups (hand 1.713×, LLVM 1.621×) are higher than the team method's (1.465×, 1.387×). The team method compares against a faster scalar core and is **conservative**; the difference mixes in the branch predictor. The LLVM/hand ratio (0.946) does not depend on the baseline.

## Questa comparison (2.8): Questa = Verilator, 80/80

**Result**: the user ran the package on the Rice server `<rice-server>` (Questa Sim-64 2023.2, the same version as <rice-server> in 1.10) on 2026-11-28, 02:20–03:18, single run, 80 runs, both configs compiled. **All 80 runs are identical to local Verilator: CCNT, TEST PASS/FAIL, SNR and end time** (`questa/compare.txt`). `analyze.py` on the Questa summary gives exactly the same tables as on the Verilator summary. So every number in this experiment (and the team-matching conclusions of 2.6/2.7) holds on the team's simulator and the team's original RTL (A).

- Results: `questa/results/` (logs, `summary.tsv`, `run_info.txt`), `questa/run.out`; server paths replaced by `<pkg>`. The original archive stays in `incoming/` (gitignored).
- Fix to the comparison tool: Verilator prints the end time in ns (not us) for runs under 1 us, so `end_us` was `-` for 49 of 80 runs (all `empty` runs and the short kernels) and their end time was not compared. `compare_questa.py` now reads `$finish at Nns` from the Verilator log for those and checks `V == round(Q/1e3)`; all 80 end times are now compared (a deliberately changed end time is caught).

Preparation:

- Package: `tools/make_package.sh` → `build/questa-embench/starbug-embench-20261128.tar.gz` (19 MB): team's original RTL (A) + 50 ELFs with side files + `runs.txt` (80 runs, same list as above).
- Server instructions: `questa-pkg/README_SERVER(.ko).md` (<rice-server> paths; start `nohup` once).
- `run_questa.sh` writes `summary.tsv` with the same columns as Verilator, so `tools/analyze.py` applies as is.
- Comparison: `tools/compare_questa.py <questa summary> verilator/summary.tsv` (CCNT, PASS/FAIL, SNR, end time). Checked: 80/80 against itself, and a deliberately inserted 1-cycle difference is caught.
- Flow checked with a stub `vsim`; the testbench's `make` was checked to do nothing without RISC-V tools.

## Files

| Path | Contents |
| --- | --- |
| `tools/build.sh` | build, `make verify`, side files (with the objdump fallback) |
| `runlist.txt` | 80-run list (paths relative to `$STARBUG_WS`) |
| `verilator/` | 80 run logs and `summary.tsv` |
| `results_verilator.md` | `analyze.py` output (tables A–F) |
| `tools/analyze.py`, `tools/compare_questa.py` | analysis, Questa comparison |
| `tools/make_package.sh`, `questa-pkg/` | server package |
| `questa/` | Questa results (2.8) and `compare.txt` |
| `logs/` | `build.log`, `verify.log`, `objdump_fallback.log` |
| `scripts/run_bench.sh` (workspace) | the 2.5 runner |

## Reproduce

```bash
source scripts/env.sh
E=experiments/2026-11-28-embench
$E/tools/build.sh
scripts/run_bench.sh $E/runlist.txt build/experiments/2026-11-28-embench/verilator -j 8
python3 $E/tools/analyze.py build/experiments/2026-11-28-embench/verilator/summary.tsv hw/cvw/examples/C/embench_starbug/presentation_assets/benchmark_summary.csv > build/experiments/2026-11-28-embench/results_verilator.md
python3 $E/tools/compare_questa.py $E/questa/results/summary.tsv build/experiments/2026-11-28-embench/verilator/summary.tsv
$E/tools/make_package.sh
```

The patched `build/llvm` (`starbug-phase4`) can be used: with all new options off its output is byte-identical to the pinned compiler's.

Compare `summary.tsv` (CCNT, result, SNR) with the committed `verilator/summary.tsv` (the committed one predates a change to `scripts/run_bench.sh` in 2.7, which now prefixes each run name with its benchmark folder, `<dir>__`; `analyze.py` and `compare_questa.py` accept both), `results_verilator.md` with the committed one, and the `compare_questa.py` output with `questa/compare.txt`. `build.sh` rewrites `logs/` in place (`git diff`). The committed output was made with `compiler/starbug-llvm` at `lock-base`; its `starbug-phase4` checker rule parses some hand-scheduled bundles differently, so for an exact match run with `git -C compiler/starbug-llvm switch --detach lock-base` (back: `git -C compiler/starbug-llvm switch starbug-phase4`).

The Questa run itself needs a Questa license on a server: copy the package from `make_package.sh` there and follow `questa-pkg/README_SERVER.md`.
