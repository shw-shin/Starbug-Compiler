# 2026-11-29: Performance of the final phase-4 build against the phase 2 baseline (plan 4.4)

English | [한국어](README.ko.md)

**Final build** (4.3, user decision 2026-11-29) = LLVM baseline (team Makefile + predict off, 2.9) + `-starbug-vliw-layout-branch-fixpoint=true` + `-starbug-vliw-scalar-interleave=4` + `-starbug-vliw-packetizer-lookahead=4`. All numbers are RTL cycles on the `starbug` core (Verilator). The final runs equal server Questa 24/24 (4.3). Speedups use the same definitions as phases 2 and 3:

| Name | Definition |
| --- | --- |
| team method | GCC scalar on `rv32gc` / cycles on `starbug` (the team's headline, 2.6) |
| same core | GCC scalar on `starbug` / cycles (2.9) |
| vs clang scalar | clang scalar on `starbug` / cycles (3.5) |
| LLVM / hand | hand-scheduled cycles / LLVM cycles (> 1: LLVM faster) |

The intermediate steps are the builds measured in 4.2. Each is identical to the build of the next step with that step's option off, so the steps add up exactly. `tools/collect.py` copies the needed results from `build/` into `data/`; `tools/tables.py` writes `logs/tables.md`.

## CMSIS-DSP (10 benchmarks; 5 = the team's headline set)

| Build | team method (5) | team method (10) | vs clang scalar (5) | LLVM / hand (5) | LLVM / hand (10) |
| --- | ---: | ---: | ---: | ---: | ---: |
| LLVM baseline (2.9) | 1.402 | 1.366 | 1.719 | 0.956 | 0.974 |
| + branch fixpoint (candidate 3) | 1.416 | 1.376 | 1.736 | 0.966 | 0.980 |
| + scalar interleave 4 (candidate 2) | 1.540 | 1.534 | 1.889 | 1.051 | 1.093 |
| + packetizer look-ahead 4 (candidate 6) = **final** | **1.596** | **1.585** | **1.958** | **1.089** | **1.129** |
| hand-scheduled (team) | 1.465 | 1.404 | 1.797 | 1.000 | 1.000 |

Same core (GCC scalar on `starbug`): 1.638 → 1.866 (5), 1.583 → 1.837 (10).

Per benchmark (`logs/tables.md`):
- **Largest gains**: lms (n128 −33.1%, n1 −34.6%) and fir (n128 −14.8%, n1 −25.4%), the two kernels 3.3 analysed.
- dct4: −5 to −7%. biquad_n128 −3.1%, rfft2048 −4.5%. rfft512: −0.3%. biquad_n1: unchanged.
- **LLVM is now faster than the hand-scheduled code on 9 of 10 benchmarks**. Only dct4_512 is 2% slower; it was 7% slower at the baseline.
- SNR: unchanged on 7. Changed where sums are split under the Makefile's `-ffast-math`: fir_n128 129 → 137, fir_n1 134 → exact, lms_n1 138 → 132 (threshold 80). dct4_512 fails as at the baseline (114 dB, known clang issue).

## Integer kernels (13, team runner)

Speedup vs clang scalar on `starbug_scalar` (the team's `run_bench.py` definition):

| baseline (3.5 runner default) | + fixpoint | + interleave 4 | **final** |
| ---: | ---: | ---: | ---: |
| 1.579 | 1.579 | 1.577 | **1.634** |

The gain comes from look-ahead 4: aes_sbox −17.5%, sad −8.7%, bitops −4.8%. binsearch is 1.8% slower, iir 0.9% and crc32 0.4%. Checksums equal clang scalar at every step, 13/13.

## Code size

| Set | What | baseline | final | ratio |
| --- | --- | ---: | ---: | ---: |
| CMSIS (10) | whole `.text`, sum | 146,798 | 165,138 | 1.125 |
| CMSIS (10) | `arm_*` functions, sum | 41,162 | 59,446 | 1.444 |
| integer (13) | whole `.text`, sum | 81,074 | 79,420 | 0.980 |

The CMSIS kernels grow by 44% (geomean of per-benchmark ratios 1.48). Most of it is the second, checked copy of each interleaved loop (candidate 2) plus its runtime overlap check. The team's own hand-scheduled binaries were +19,898 B in total (3.1 (b)); the final LLVM build is +18,340 B over the baseline.

## Conclusions

1. **Against the phase 2 baseline the final build is 1.14× faster on the team's 5 headline benchmarks** (team-method geomean 1.402 → 1.596) and 1.16× on all 10 (1.366 → 1.585). The team reported that their compiler recovers 95.6% of hand scheduling. The final build reaches **108.9%** (5) and 112.9% (10).
2. Almost all of the gain comes from two changes that work only together with the bundling hardware:
   - candidate 2, alias information before register allocation: +8.8% on the 5;
   - candidate 6, a shorter packetizer look-ahead: +3.6%.
   Candidate 3 (branch sizes) adds +1.0%.
3. Integer kernels gain 3.5% (look-ahead alone); no kernel is wrong at any step.
4. The cost is CMSIS kernel code size (+44%), about the same total growth as the team's hand-scheduled code.

## Files

- `tools/collect.py` (gather RTL results → `data/cmsis_cycles.tsv`, `data/int_cycles.tsv`), `tools/size.py` (→ `data/code_size.tsv`), `tools/tables.py` (→ `logs/tables.md`)
- `data/`, `logs/tables.md`

## Reproduce

```bash
source scripts/env.sh
E=experiments/2026-11-29-phase4-perf
python3 $E/tools/collect.py && python3 $E/tools/size.py && python3 $E/tools/tables.py > $E/logs/tables.md
```

`collect.py` and `size.py` read the build directories of 2.9, 3.5, 4.2 and 4.3 (`build/experiments/…`); `tables.py` needs only `data/`.
