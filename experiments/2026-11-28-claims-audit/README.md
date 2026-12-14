# 2026-11-28: Checking the team's remaining numeric claims (plan 3.1)

English | [한국어](README.ko.md)

Question: phases 1–2 reproduced the team's headline tables. Which numeric claims in the team's paper notes (`compiler/starbug-llvm/docs/paper/`) were not yet compared, and do they hold? Three were checked here: (a) the ablation table (02-results §5), (b) the code-size table (02-results §8), (c) the unroll "knee is 8" claim (03-compiler §6). Two counting questions from earlier phases were also settled. The full claim-by-claim list is in [`notes/phase3-1-differences.md`](../../notes/phase3-1-differences.md).

## Conclusion

| Claim | Result |
| --- | --- |
| (a) Ablation: bundled instructions per kernel, 7 settings × 4 kernels | **24/24 equal** with the layout pass off (the table predates the layout-pass commit). We also fill the team's blank `dct4` `-g` cells: 114 / 116 / 230 / 233. With the layout pass on, every count is lower (it splits bundles at line boundaries) |
| (b) Code size of the hand-scheduled binaries | **30/30 equal** (text, rodata, alloc × scalar and hand × 10 benchmarks); suite total +19,898 B equal. **But the "geomean size ratio 1.057×" is the ratio of all allocated bytes (text + data), not of text**: the text ratio is 1.147× |
| (c) "Unroll knee is 8 (max 16)" | **Cannot be tested on this suite.** With factor/max 4/8, 16/32 and 64/512 the disassembly of all 10 benchmarks is **identical** to the default (8/16). The knobs only act on constant-trip-count loops, and the team's Makefile sets `force-unroll=false`; CMSIS loops have runtime trip counts. No RTL runs were needed (same code → same cycles) |
| 03-compiler §5 "cutting fir's straddles from 16 to 5 bought 0.34%" | 0.34% equal (V1 → V2 cycles). **16 and 5 count different things**: 16 = all straddling bundles in the whole V1 ELF (7 in `arm_fir_f32`, 7 in `snr_f32`, 2 elsewhere); 5 = those in `arm_fir_f32` alone in the baseline (whole ELF: 8). Same function both times: 7 → 5 |
| 02-results §2.1 "`-mno-relax`, layout off" column | Still not reproduced (see 2.7). New evidence: the team's paper notes (`starbug-llvm` `5b35333`) and the pinned compiler commit (`4a1edc71c7c9`, the layout-pass commit) are both dated 2026-08-30, and the fork has no later commit. The column was probably measured on an uncommitted state that day; this cannot be checked. The team's conclusions built on it (`-mno-relax` alone costs fir ~6%; "+2.97% defensible") are therefore unverified: in our build, `-mno-relax` with layout off makes fir slightly *faster* (126,564 vs 126,983) |

## (a) Ablation

Team columns vs ours (layout off). "base" = all three ablation flags false; each "+" turns one back on. No-`-g` builds add `-g0` after the Makefile's `-gdwarf-2`.

| kernel (object) | base | +FP | +FP+WAR | base `-g` | +FP | +FP+dbg | +FP+dbg+WAR |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| `arm_biquad_cascade_df2T_f32` | 69 = | 155 = | 156 = | 40 = | 40 = | 144 = | 144 = |
| `arm_fir_f32` | 151 = | 163 = | 165 = | 71 = | 77 = | 159 = | 161 = |
| `arm_cfft_radix8_f32` | 80 = | 195 = | 237 = | 64 = | 100 = | 190 = | 232 = |
| `arm_dct4_f32` | 221 = | 233 = | 237 = | 114 (—) | 116 (—) | 230 (—) | 233 (—) |

`=`: equal to the team; `(—)`: blank in the team's table. With our baseline (layout on, predict off) the final column is 136 / 150 / 216 / 215. Full data: `logs/ablation.tsv`.

The counts are static (members of all safe bundles in the object file, as the team checker's `bundled_instructions`), per source-file object: `arm_cfft_radix8_f32` is a file name; the function inside is `arm_radix8_butterfly_f32`.

## (b) Code size

`logs/code_size.md`. "text" = all executable sections (`.text`, `.text.*`, `.text.init`), as in the team's `benchmark_summary.csv`; `.text` alone gives other numbers (first attempt, 10/30). Hand-scheduled growth over scalar: fir +5.8%, lms +9.3%, biquad +2.7%, dct4 +39–40%, rfft +19–21%, as the team says.

Not in the team's table (the team warns not to reuse it for compiled code): the LLVM baseline binaries are 13.8–50.2% larger than GCC scalar (suite total +32,072 B, geomean text ratio 1.259×). This mixes two compilers (clang vs GCC) and the hints, so it is not the cost of bundling alone.

## (c) Unroll

`tools/build_unroll.sh` builds all 10 benchmarks on the baseline with `-starbug-vliw-unroll-factor=F -starbug-vliw-max-unroll=M`. Comparison of `objdump -d -z --no-addresses` output: identical to the baseline in 10/10 for every setting. The team itself notes (03-compiler §6) that `force-unroll` and the machine pipeliner do not change these kernels "because CMSIS already unrolls in the source"; the same holds for the unroll factor. Where the knee of 8 was measured is not documented; the integer kernels in `rvr-starbug/bench` (plan 3.5) may be the place to test it.

**Pitfall (recorded so it is not repeated)**: a first byte comparison ran without `source scripts/env.sh`, so the shell found a Xilinx Vitis `riscv64-unknown-elf-objcopy` first on `PATH`; it failed writing to `/dev/stdout` and every hash was of empty input ("identical" for a wrong reason). Redone with the workspace toolchain on disassembly text (4,082 lines for fir).

## Method

- `tools/build_ablation.sh`: one copy of `embench_starbug`; the 4 kernel objects built with the team's object rule (`.build-starbug/%.o`, `STARBUG_BUILD_DIR` overridden per setting), `EXTRA` carrying the flags. 56 compiles, seconds.
- `tools/count_bundled.py`: imports the team's `starbug_bundle_check.py` (`disassemble`, `analyse`), counts members of safe bundles per object.
- `tools/code_size.py`: section sizes from `readelf -SW`, compared with the team CSV.
- `tools/build_unroll.sh`: 3 settings × 10 benchmarks, bundle check (all legal).
- Static straddle counts: `starbug_bundle_check.analyse` warnings ("line"), per function, on the V1 (`2026-11-28-llvm-diff/layout_off`), default (`2026-11-28-embench`) and baseline builds.
- Builds: `build/experiments/2026-11-28-claims-audit/` (not in git).

## Reproduce

```bash
source scripts/env.sh
E=experiments/2026-11-28-claims-audit
B=build/experiments
$E/tools/build_ablation.sh                                         # -> $E/logs/ablation.tsv
experiments/2026-11-28-embench/tools/build.sh                     # hand-scheduled and GCC scalar ELFs
experiments/2026-11-28-coverage-ilp/tools/build_baseline.sh       # LLVM baseline ELFs
python3 $E/tools/code_size.py hw/cvw/examples/C/embench_starbug/presentation_assets/benchmark_summary.csv \
  $B/2026-11-28-embench/C/embench_starbug $B/2026-11-28-coverage-ilp/predict_off/embench_starbug
$E/tools/build_unroll.sh                                           # -> $B/2026-11-28-claims-audit/unroll_F_M/
OD="riscv64-unknown-elf-objdump -d -z --no-addresses"
for fm in 4_8 16_32 64_512; do for d in $B/2026-11-28-coverage-ilp/predict_off/embench_starbug/*/; do
  b=$(basename $d); e=${b}_starbug.elf; [ -f $d$e ] || continue   # skip common/, presentation_assets/
  cmp -s <($OD $d$e | grep -v 'file format') <($OD $B/2026-11-28-claims-audit/unroll_$fm/embench_starbug/$b/$e | grep -v 'file format') \
    && echo "$fm $b identical" || echo "$fm $b DIFFERENT"
done; done
```

Run after `source scripts/env.sh` (see the pitfall in (c)). The compiler options used here are unchanged by the patches, so the `starbug-phase4` build gives the pinned compiler's output.
Compare with `logs/ablation.tsv`, `logs/code_size.md` and `logs/verify_unroll_*.log`; every unroll setting should print `identical` for all 10 benchmarks. The disassembly comparison and the static straddle counts (fir 16 vs 5) were done by hand without a script; the loop above is a reconstruction of the comparison, rerun on 2026-12-13 with the committed result (30/30 identical). The straddle counts have no command here.
