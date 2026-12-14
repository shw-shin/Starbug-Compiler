# 2026-11-27: Hand-scheduled integer benchmarks on RTL (plan 1.7)

English | [한국어](README.ko.md)

Goal: build dp, fir_filter and fft from `starbug_benchmarks` three ways (scalar, hand-scheduled VLIW, empty function), measure correctness and cycles on the starbug RTL (Verilator), and compare with the team's figures (Dot Product 1.51×, FIR 1.38×, FFT 1.22×).

## Method

| Item | Details |
| --- | --- |
| cvw | `hw/cvw` `starbug-verilator` `db201dcc6`, `source scripts/env.sh` |
| Sources | `hw/cvw/examples/C/starbug_benchmarks` (`56535e3`), each Makefile's `SCALAR_SRC`/`VLIW_SRC`/`EMPTY_SRC`: dp `dp_vliw_basic.S`, fir `fir_filter_vliw_unrolled.S`, fft `fft_vliw_cordic.S` |
| Build | `tools/build.sh`: same gcc command as the Makefiles' `*-wally` targets (`-O2 rv32gc`, `common/crt.S` + `test.ld`). Output in `build/experiments/2026-11-27-handsched-bench/` (submodule untouched). The team's `run_wsim_bench.sh` runs `make clean` and Questa, so it was not used |
| Measurement | The drivers do not measure cycles, and fir prints no results. Without editing sources, `tools/kernel_wrap.c` is linked **last** via `-Wl,--wrap=<kernel>`; it prints `mcycle`/`minstret` around each kernel call and an FNV-1a checksum of the output buffer. Checked that the kernel address is the same with and without the wrapper (all `0x800001c6`), since moving bundles changes which ones cross a line (1.9) |
| Warm | The dp and fft drivers call the kernel once, so cold I-cache cost is included. `-DKW_WARM` runs the kernel once more (unmeasured) before the first call. fir is called 128 times, so calls 2+ are warm |
| Bundle observation | `+STARBUG_VLIW_DEBUG` + `experiments/2026-11-27-bundle-issue/tools/bundle_trace.py --func <kernel>` (`--func` mode added now). Dynamic counts of line-crossing hints from a `spike -l` log (`tools/hint_dyn.py`) |

ELF sha256 prefixes (builds without wrapper): dp scalar `7139e2bd48b3270d`, vliw `8d846dd717ce2313`; fir scalar `98c41cb806540d67`, vliw `7551b8ff68a18848`; fft scalar `f174841e6f355aab`, vliw `d64c678164cc55da`.

## Results

### Correctness

Scalar and VLIW output checksums match on both Spike and starbug RTL: dp `b123a6e7`, fir `e5598959`, fft `8a1cfc11` (`logs/spike_*.log`, `logs/starbug_*.log`).

### Cycles (starbug RTL, one kernel call)

| Kernel | Condition | Scalar | VLIW | Empty | Speedup (empty subtracted) | Team figure |
| --- | --- | --- | --- | --- | --- | --- |
| dp (len 32) | cold | 489 | 430 | 26 | 1.15× | |
| dp | **warm** | 368 | 255 | 13 | **1.47×** | 1.51× |
| fir (32 samples, 5 taps) | first call (cold) | 2798 | 2237 | 26 | 1.25× | |
| fir | **calls 2–128 (warm)** | 2600 | 1895 | 8 | **1.37×** | 1.38× |
| fft (32 points) | cold | 18620 | 15436 | 26 | 1.21× | |
| fft | **warm** | 18078 | 14462 | 12 | **1.25×** | 1.22× |

Logs: `logs/starbug_<kernel>_<variant>[_warm].log`. The scalar baseline runs on the same starbug core (branch prediction off; see 1.9).

### Were the bundles actually accepted?

| Kernel | Static hints | Hints crossing a line | Bundles seen in Decode | Executed hints that cross a line (Spike) |
| --- | --- | --- | --- | --- |
| dp | 8 | 2 | 6 | 16/64 (25.0%) |
| fir | 22 | 1 | 21 | 2176/31104 (7.0%) |
| fft | 50 | 9 | 41 | 312/1546 (20.2%) |

Same as 1.9: exactly the bundles that cross a 64 B I-cache line were never accepted, and all others were (`logs/bundle_trace_*.txt`, `logs/hint_dyn_*.txt`). Those bundles run in order. How much a layout fix would gain was not measured (see interpretation 4).

## Interpretation

1. **The hand-scheduled benchmarks are correct on Verilator RTL, and the warm numbers match the team's** (dp 1.47 vs 1.51, fir 1.37 vs 1.38, fft 1.25 vs 1.22). This is the last check of phase 1 reproduction.
2. **How the team measured is not documented.** 1.51/1.38/1.22 appear in Fig. 1 of the Writeup 594 PDF (2026-03-13), with no measurement conditions (simulator, data size, cold/warm, baseline). The LaTeX source in the same repository (`docs/starbug-fp-docs/EuCAP2016_template.tex:139-146`) looks like an earlier draft that calls the same figure "placeholders" and lists FFT as "expected 1.5" (the PDF has no such wording). The team's MPACT log (summary, "starbug-benchmarks" section) shows dp about 11–14% faster, close to our cold figure (1.15×). Details: `notes/phase1-verilator-report.md` section 3.
3. **On starbug `minstret` is not an instruction count.** E.g. dp VLIW is 270 instructions on Spike but `minstret` reads 184; retirements on worker lanes 1–3 appear not to be counted. Use Spike instruction counts for IPC.
4. **Some bundles are rejected for line crossing.** 20% of executed hints in fft and 25% in dp are not issued as bundles. This is a rejection share; **the cycle cost was not measured**. The midterm report §IV says an estimate that "line-crossing bundles cost FIR 20% of runtime" was wrong: removing most of them gained only 0.34%. This is the problem the compiler's layout pass addresses (links to 3.3).

## Reproduce

```bash
source scripts/env.sh
experiments/2026-11-27-handsched-bench/tools/build.sh      # build/experiments/2026-11-27-handsched-bench/
cd hw/cvw
wsim starbug --elf ../../build/experiments/2026-11-27-handsched-bench/fir/fir_test_vliw_wally_kw.elf --sim verilator
```

Note: `hw/cvw/sim/verilator/wkdir` is now 5.0 GB (~230 MB per ELF).
