# 2026-11-28: LLVM test compile and static bundle check (plan 2.2, 2.3)

English | [한국어](README.ko.md)

Goal: check end to end, once, that the Starbug LLVM built in 2.1 (`build/llvm`, `4a1edc71c7c9`) forms bundles, that its binaries give correct results, and that they pass the static check. This is a check before the formal measurements (5 CMSIS-DSP kernels, 2.4–2.7).

## Method

| Step | Details |
| --- | --- |
| (a) Test compile | `starbug-llvm/starbug-tests/{dot_product,fir_filter,matmul}.c` to `.s` with the team's `compile_starbug.sh` as is (our clang, `-O3 -mcpu=starbug-vliw`, forced unroll 32) |
| (b) Benchmark build | dp, fir_filter, fft from `starbug_benchmarks`, running **each Makefile's `starbug-compile` target as is** (clang `-O3 -march=rv32imac_zicsr -mcpu=starbug-vliw` + the Makefile's `-mllvm` options: forced unroll off, MachinePipeliner off, single hints off; GCC for `syscalls.c` and the link), in copies of the folders (`build/experiments/2026-11-28-llvm-smoke/`) |
| Measurement | The same objects relinked with the 1.7 wrapper (`kernel_wrap.c`) last (`-Wl,--wrap`), cold and warm. Kernel address: same for dp and fft; fir moved by 0x40 (one line), but the kernel `.text` is 64 B aligned, its 374 instructions are identical and their line offsets unchanged (the call in `main` got farther, was not relaxed, and grew) |
| Correctness | Output checksums on Spike and starbug Verilator compared with 1.7 (GCC scalar, hand-scheduled) |
| Static check (2.3) | `starbug-llvm/tools/starbug_bundle_check.py <ELF> --objdump … --warnings --json` (the Makefile's ELF, without wrapper) |
| Bundle observation | `+STARBUG_VLIW_DEBUG` + `bundle_trace.py --func <kernel>` |
| Scripts | `tools/build.sh`, `tools/run.sh`. The Verilator model is the `starbug_xcheck` model from the 1.10 baseline, reused |

## Results

### (a) Test compile

| File | Hints |
| --- | --- |
| dot_product | 20 |
| fir_filter | 32 |
| matmul | 73 |

Bundle hints (`c.li zero,N`) are emitted. No compile errors or warnings.

### (b) Correctness

For all three kernels the LLVM binaries' output checksums on Spike and RTL equal 1.7's: dp `b123a6e7`, fir `e5598959`, fft `8a1cfc11`.

### 2.3 Static check (`starbug_bundle_check.py`, whole ELF)

| | dp | fir | fft |
| --- | --- | --- | --- |
| Hints | 29 | 84 | 174 |
| Instructions in bundles (share) | 68 (4.3%) | 221 (12.5%) | 425 (18.1%) |
| Bundle sizes {2,3,4} | 20, 8, 1 | 49, 17, 18 | 124, 23, 27 |
| Static ILP | 1.025 | 1.084 | 1.119 |
| **UNSAFE bundles** | **0** | **0** | **0** |
| Bundles with warnings | 7 (all WAR) | 22 (WAR 13, line straddle 10) | 65 (WAR 57, line straddle 20, some overlap) |

WAR is allowed by the hardware contract (all lanes read first) and the checker classifies it as "safe".

### Cycles (starbug RTL, one kernel call)

| Kernel | Condition | GCC scalar (1.7) | Hand-scheduled (1.7) | **Starbug LLVM** |
| --- | --- | --- | --- | --- |
| dp | cold | 489 | 430 | 445 |
| dp | warm | 368 | 255 | **234** |
| fir | 128th call | 2600 | 1895 | **2384** |
| fft | cold | 18620 | 15436 | 16399 |
| fft | warm | 18078 | 14462 | **15341** |

Warm speedups (empty-function cycles subtracted using the 1.7 GCC values): dp LLVM **1.61×** (hand 1.47×), fir **1.09×** (hand 1.37×), fft **1.18×** (hand 1.25×).

### Bundle observation

Kernel hints crossing a line: dp 0/26, fir 9/75, fft 20/170. As in phase 1, only line-crossing bundles were rejected. Hints that cross a line yet show as "seen" in `bundle_trace` (fir 2, fft 2) all have an identical bundle at another address that fits in its line (the tool matches by contents; the limitation is now noted in the tool). Hints that fit but were seen 0 times appear to be on paths not executed at this data size (not verified).

## Interpretation and caveats

- **2.2 and 2.3 pass**: our LLVM build forms bundles, results are correct, and there are no illegal bundles.
- **The cycle numbers are preliminary.** The team's LLVM result (midterm 1.402×) is for CMSIS-DSP float kernels; LLVM results for these integer kernels are not in the team documents. The Makefile options are a "conservative" set (forced unroll off, etc.). The formal comparison is 2.4–2.7. Still, per-kernel differences are large: dp beats hand scheduling while fir gets only part of the hand-scheduled gain (to analyze in 3.3).
- **The LLVM output also has line-crossing bundles** (fir 10, fft 20 by the checker). The layout pass is on by default (`-starbug-vliw-bundle-layout=true`). Rebuilding with `-mno-relax` gives fir 9, fft 20, so linker relaxation is not the main cause. It may relate to the "static branch-size guess in the layout pass" that the midterm report §IV lists as remaining work (3.3; phase 4 candidate "fixed-point branch-size model").
- Empty-function cycles were subtracted using the GCC build (no LLVM empty build). The overhead is 8–13 cycles, so the effect on conclusions is small.

## Files

| Path | Contents |
| --- | --- |
| `tools/build.sh` | (a) test compile, (b) benchmark builds and wrapper links |
| `tools/run.sh` | Spike, checker, Verilator (reused model), bundle observation |
| `logs/` | `spike_*`, `starbug_*` run logs, `bundle_check_*.{txt,json}`, `bundle_trace_*.txt` |
| `build/experiments/2026-11-28-llvm-smoke/` | build outputs and debug logs (not in git) |

## Reproduce

```bash
source scripts/env.sh
E=experiments/2026-11-28-llvm-smoke
$E/tools/build.sh
$E/tools/run.sh
```

The patched `build/llvm` (`starbug-phase4`) can be used: with all new options off its output is byte-identical to the pinned compiler's. The wrapper and trace tool come from `experiments/2026-11-27-handsched-bench` and `experiments/2026-11-27-bundle-issue` (in the repo); `run.sh` builds the `starbug_xcheck` Verilator model if it is missing.

`run.sh` rewrites `logs/` in place: compare with `git diff` (checksums, cycles, `bundle_check_*`, `bundle_trace_*`). The committed logs were made with `compiler/starbug-llvm` at `lock-base` (pinned checker); these steps check only LLVM output, but for an exact match run with `git -C compiler/starbug-llvm switch --detach lock-base` (back: `git -C compiler/starbug-llvm switch starbug-phase4`).
