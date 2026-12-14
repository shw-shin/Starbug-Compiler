# 2026-11-29: Several accumulators, and what limits the filter loops after that (plan 4.2, candidate 6)

English | [한국어](README.ko.md)

3.3 found that fir and the lms filter loop are bound by one `fmadd` accumulator chain: each `fmadd` waits 2 cycles for the previous one. More accumulators are allowed by the Makefile's `-ffast-math`, though they change the FP summation order. This candidate measures that on the new reference.

**Reference** (since candidate 2): LLVM baseline + `-starbug-vliw-layout-branch-fixpoint=true` + `-starbug-vliw-scalar-interleave=4`. CMSIS geomean (team method) 1.540 (5) / 1.534 (10); integer kernels 1.577. The `ref` builds are identical to candidate 5's (CMSIS 10/10, integer 13/13). Core: `starbug` RTL (Verilator). **No compiler change in this candidate**: only existing LLVM and team options.

## 1. The reference already has two accumulators

Candidate 2 let the loop vectorizer interleave scalar loops. The 16-tap filter loops of fir and lms are now interleaved by 2, so they have **two accumulators** (`fa3`/`fa4`). With the measured 2-cycle FP latency, two chains already hide the `fmadd` latency. The count is capped at 2 by the upstream option `-max-nested-scalar-reduction-interleave` (default 2), which applies to reductions inside an outer loop.

## 2. More accumulators: small gain

Variants: `r4` = that option set to 4; `r8-s8` = 8, with the scalar interleave cap raised to 8 (`logs/cycles_accumulators.md`).

| | ref | r4 | r8-s8 |
| --- | ---: | ---: | ---: |
| fir_n128 | 112,072 | 106,550 (−4.9%) | 106,867 |
| lms_n128 | 259,940 | 259,055 (−0.3%) | 256,536 |
| geomean (5) / (10) | 1.540 / 1.534 | 1.557 / 1.548 | 1.553 / 1.558 |

The loop model of 3.3 (`logs/loop_model.txt`) shows why. Each 16-tap iteration has 32 loads, and with one memory operation per bundle that sets a floor of 32 issue groups + 2 for the back-edge = **34 cycles**. The reference loop already has 35–37 groups. Its stalls (14 per iteration) are not in the accumulator chain but **load → use**: the `fmadd` sits in the bundle right after the load that feeds it.

## 3. The stalls come from the packetizer's look-ahead

The listing (`logs/listing_r4_fir.txt`) shows the pattern. Bundles pair the next load with an `fmadd` that uses the load from the group just before. Two things were tried:
- **Borrowed scheduling models** (`-mtune=rocket`, `sifive-7-series`, `andes-45-series` on `r4`): the loop model does not change (50/50/50), and RTL geomeans drop (1.527 / 1.522 / 1.557). The pre-RA schedule is not what decides the final order.
- **Team packetizer options**: `prefer-mac-overlap=false` and `prefer-lsu-anchored-packets=false` change nothing. `-starbug-vliw-packetizer-lookahead` (default 64) does. The greedy packetizer pulls each `fmadd` up from as far as 64 instructions ahead, right behind its load. With a short look-ahead, the loads run ahead of their uses.

Loop model, fir / lms 16-tap loop, cycles per iteration: ref 51 / 53; `r4` 50 / 49; `r4` + look-ahead 2: 40 / 41; **`r4` + look-ahead 4: 38 / 41**; look-ahead 8: 45 / 43. Look-ahead 4 without `r4` gives 48 / 48, so the two act together.

RTL, CMSIS (`logs/cycles_lookahead_tune.md`):

| | ref | ref_la4 | r4_la2 | **r4_la4** | r4_la8 |
| --- | ---: | ---: | ---: | ---: | ---: |
| fir_n128 | 112,072 | 107,831 | 94,391 | **94,278 (−15.9%)** | 106,552 |
| lms_n128 | 259,940 | 231,411 | 220,508 | **220,011 (−15.4%)** | 230,267 |
| biquad_n128 | 3,134 | 3,038 | 3,278 | 3,038 | 3,134 |
| dct4_2048 | 224,222 | 221,788 | 222,964 | 221,788 | 225,555 |
| rfft2048 | 87,764 | 85,159 | 86,664 | 85,159 | 89,036 |
| **geomean (5)** | 1.540 | 1.596 | 1.633 | **1.657** | 1.599 |
| geomean (10) | 1.534 | 1.585 | 1.613 | **1.630** | 1.577 |
| LLVM / hand (5) | 1.051 | | | **1.131** | |

Integer kernels (`logs/int_cycles.md`, geomean vs clang scalar):

| ref | r4 | la4 | r4_la4 |
| ---: | ---: | ---: | ---: |
| 1.577 | 1.565 | **1.634** | 1.612 |

Look-ahead 4 helps the integer kernels too (aes_sbox −18%, sad −10%; the worst is binsearch +1.8%). `r4` makes the integer `sad` reduction 10% slower, so `r4_la4` is below `la4` there.

## 4. Correctness

- 0 unsafe bundles in every CMSIS and integer build (candidate 4 checker).
- CMSIS: all PASS except dct4_512 (114 dB, fails in every build including the baseline). The SNR changes only where sums are split: fir_n128 137 → 140, lms_n1 132 → exact. The tight lms_n128 stays at 81 (threshold 80).
- Integer kernels: checksums equal clang scalar, 13/13 in all variants.
- The candidate 2 overlap test (`alias_test`, 485 cases) built with `r4_la4` passes on RTL.

## Conclusions

1. **More accumulators alone give little** (+1.1% on the 5 benchmarks): the reference already has two, enough for the 2-cycle FP latency.
2. **The real limit after that was load → use stalls made by the packetizer**. Its 64-instruction greedy look-ahead pulls consumers next to their loads. A short look-ahead (4) brings the fir loop to 38 cycles per 16 taps in the model, near the 34-cycle memory floor.
3. **With both** (`r4` + look-ahead 4), the CMSIS geomean goes from 1.540 to **1.657** (5) and 1.630 (10). LLVM is then 13% faster than hand scheduling on the 5 benchmarks, and fir and lms each gain ~15%. Integer kernels gain with look-ahead 4 alone (1.634); `r4` costs them a little (1.612).
4. A latency-aware packetizer would do this per loop instead of with a global knob. That is the proper form of candidate 1, now that aliasing is solved. It is not done here.

## Suggested reference (user decides)

- `+ -starbug-vliw-packetizer-lookahead=4`: helps both suites (CMSIS 1.596 alone, integer 1.634).
- `+ -max-nested-scalar-reduction-interleave=4` as well: best on CMSIS (1.657), a little worse on integer (1.612 vs 1.634).

## Files

- `tools/build_cmsis.sh` (variants `ref`, `rN`, `rN-sM`, suffixes `_tCPU`, `_laN`), `tools/build_int.sh` (`ref`, `rN`, `laN`, combined with `_`), `tools/cycles_table.py` (`REF_SUMMARY` = reference RTL summary), `tools/dis_to_listing.py` (objdump → listing for `loop_model.py`)
- `runlist.txt`, `runlist2.txt`, `runlist_int.txt`, `runlist_alias_test.txt`
- `logs/`: `cycles_accumulators.md`, `cycles_lookahead_tune.md`, `int_cycles.md`, `loop_model.txt`, `listing_*.txt`, `alias_test_rtl.tsv`, `verify_*.log`
- Builds and RTL logs: `build/experiments/2026-11-29-multi-accumulator/` (not in git)

## Reproduce

**Run first**: `2026-11-28-alias-versioning` (its `rtl_ia/summary.tsv` is the reference, `REF_SUMMARY`).

```bash
source scripts/env.sh
E=experiments/2026-11-29-multi-accumulator
$E/tools/build_cmsis.sh ref r4 r8-s8 r4_trocket r4_tsifive-7-series r4_tandes-45-series ref_la4 r4_la2 r4_la4 r4_la8
scripts/run_bench.sh $E/runlist2.txt build/experiments/2026-11-29-multi-accumulator/rtl2 -j 8
REF_SUMMARY=$PWD/build/experiments/2026-11-28-alias-versioning/rtl_ia/summary.tsv \
  python3 $E/tools/cycles_table.py build/experiments/2026-11-29-multi-accumulator/rtl2/summary.tsv r4_la4
$E/tools/build_int.sh ref r4 la4 r4_la4
scripts/run_bench.sh $E/runlist_int.txt build/experiments/2026-11-29-multi-accumulator/rtl_int -j 8
python3 experiments/2026-11-28-unroll-knobs/tools/int_table.py build/experiments/2026-11-29-multi-accumulator/rtl_int r4 la4 r4_la4
```
