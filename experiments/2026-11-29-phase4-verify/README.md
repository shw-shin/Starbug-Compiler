# 2026-11-29: Correctness of the final phase-4 build (plan 4.3)

English | [한국어](README.ko.md)

**Final phase-4 reference** (user decision, 2026-11-29): the LLVM baseline (team Makefile + `-starbug-vliw-layout-predict-cond-branch=false`, 2.9) plus three options from phase 4:

| Option | Candidate | Code |
| --- | --- | --- |
| `-starbug-vliw-layout-branch-fixpoint=true` | 3: branch sizes in the layout pass | `llvm-project` `6c48c382d112` |
| `-starbug-vliw-scalar-interleave=4` | 2: runtime alias check via scalar interleaving | `e5541f7f1fba` |
| `-starbug-vliw-packetizer-lookahead=4` | 6: shorter packetizer look-ahead (existing team option) | none |

Not in the reference: 4 accumulators (candidate 6, CMSIS-only gain), honoured unroll factor (candidate 5). Compiler: `build/llvm` from `compiler/llvm-project` branch `starbug-phase4` at `f7af93a25fd6` (clean tree). Checker: `compiler/starbug-llvm` `starbug-phase4` `13f545f` (candidate 4 rules).

`tools/build_final.sh` builds, with this compiler:
- the 10 CMSIS benchmarks and the overlap test with the final flags;
- the 13 integer kernels with the team runner and the same three options;
- regression builds with every phase-4 option off.

## Checks

| Check | Result | Record |
| --- | --- | --- |
| Final ELFs are the ones measured in 4.2 | CMSIS = candidate 6 `ref_la4` 10/10, integer = `la4` 13/13 (full disassembly) | `logs/same_code.txt` |
| **All phase-4 options off = pinned compiler output** | CMSIS = 2.9 baseline 10/10; integer starbug = 3.5 runner default 13/13; integer clang scalar = 3.5 13/13 | `logs/same_code.txt` |
| Bundle checker (any-lane PC/control-flow rule, RAW/WAW, lanes) | 0 unsafe in all 24 final ELFs and all 23 regression ELFs | `build/.../verify.log` |
| RTL (Verilator, `starbug`) | CMSIS: 9 PASS + dct4_512 FAIL (114 dB < 118: the known clang failure, the same in the 2.9 baseline and with plain clang, 3.5). Integer: 13/13 checksums equal clang scalar. Overlap test: 485/485 | `logs/rtl_summary.tsv`, `logs/int_rtl.md` |
| **Spike (sequential ISA model) = RTL** | 24/24 identical result, SNR and checksum | `logs/spike_vs_rtl.txt` |
| LLVM/clang unit tests | 3/3 PASS (packetizer, scalar interleave, honour unroll factor) | `logs/unit_tests.txt` |
| Checker self-test (on a copy) | all pass (incl. the 3 lane-0 cases of candidate 4) | `logs/unit_tests.txt` |
| **Server Questa = Verilator** | 24/24 identical: result, CCNT, SNR, `STARBUG_BENCH` cycles/instret/checksum, and end time (user's run on `<rice-server>`, Questa Sim-64 2023.2, team's original RTL, 2026-11-29 00:38–00:52) | `questa/compare.txt`, `questa/compare_summary.txt` |

SNR compared with the 2.9 baseline. Unchanged: biquad 104/105, dct4_2048 109, dct4_512 114, lms_n128 81, rfft 136/139. Changed by split sums (allowed by the Makefile's `-ffast-math`):
- fir_n128 129 → 137;
- fir_n1 134 → exact;
- lms_n1 138 → 132 (threshold 80).

Spike executes a hint as an ordinary `c.li x0` and the rest one by one. So Spike = RTL means every bundle the compiler formed gives the same result as sequential execution, on all 24 programs.

## Server Questa (plan 2.8 method)

`tools/make_package.sh` packages the 24 runs with the team's original RTL (`rtl/A_lock-base`) and the 2.8 scripts. Output: `build/questa-phase4/starbug-phase4-20261129.tar.gz` (6.4 MB; sha256 `52f691cc…52061`). Steps: `questa-pkg/README_SERVER.md` (copied into the package as `README.md`). When the results are back:

```bash
mkdir -p /tmp/q && tar xzf experiments/2026-11-29-phase4-verify/incoming/results-*.tar.gz -C /tmp/q
python3 experiments/2026-11-29-phase4-verify/tools/compare_questa.py /tmp/q/results build/experiments/2026-11-29-phase4-verify/rtl
```

`compare_questa.py` checks TEST PASS/FAIL, CCNT, SNR and the integer kernels' `STARBUG_BENCH` lines (cycles, instret, checksum). The 2.8 tool `experiments/2026-11-28-embench/tools/compare_questa.py` also compares end times from the summaries.

**Result**: the user ran the package on `<rice-server>` (Questa Sim-64 2023.2; compile 11 s, 24 runs in 15 min). Unpacked into `questa/results/` (with `questa/run.out`; server paths replaced by `<pkg>`, as in 2.8; the archive in `incoming/` is git-ignored). Both tools: **24/24 identical**, including end times. The final phase-4 numbers hold on the team's simulator and RTL.

## Files

- `tools/build_final.sh`, `tools/same_code.sh`, `tools/int_check.py`, `tools/spike_check.sh`, `tools/make_package.sh`, `tools/compare_questa.py`
- `questa-pkg/` (`run_questa.sh`, `compile.do`, `check_env.sh` from 2.8; `README_SERVER*.md`)
- `runlist.txt` (24 runs)
- `logs/`: `same_code.txt`, `rtl_summary.tsv`, `int_rtl.md`, `spike_vs_rtl.txt`, `unit_tests.txt`
- `questa/`: server results (`results/`, `run.out`), `compare.txt`, `compare_summary.txt`
- Builds, RTL and Spike logs: `build/experiments/2026-11-29-phase4-verify/` (not in git); package `build/questa-phase4/`

## Reproduce

```bash
source scripts/env.sh
E=experiments/2026-11-29-phase4-verify
$E/tools/build_final.sh cmsis int alias off
scripts/run_bench.sh $E/runlist.txt build/experiments/2026-11-29-phase4-verify/rtl -j 8
python3 $E/tools/int_check.py build/experiments/2026-11-29-phase4-verify/rtl
$E/tools/spike_check.sh $E/runlist.txt build/experiments/2026-11-29-phase4-verify/rtl build/experiments/2026-11-29-phase4-verify/spike
$E/tools/make_package.sh
```
