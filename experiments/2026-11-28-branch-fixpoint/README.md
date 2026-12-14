# 2026-11-28: Fixed-point branch-size model in the layout pass (plan 4.2, candidate 3)

English | [한국어](README.ko.md)

3.3 found that the LLVM fir hot loop keeps a line-crossing (declined) bundle because the layout pass sizes a `beqz` as 4 bytes while the assembler emits a 2-byte `c.beqz` (with the baseline's predict-off setting). The team names a fixed-point branch-distance model as the fix (03-compiler §4.4). This candidate implements it.

## Change (`compiler/llvm-project`, local branch `starbug-phase4`, commit `6c48c382d112`; backup `patches/llvm-project/0001-…patch`)

`llvm/lib/Target/RISCV/StarbugVLIWBundleLayout.cpp`, new option **`-starbug-vliw-layout-branch-fixpoint`** (default **off**, so the pinned behaviour and all earlier measurements stay reproducible with the same `clang`):

- Before each repair round, the pass lays out the function and sizes every branch that has a compressed form, as the assembler does. These are `beq`/`bne` against `x0` with a `C` register (`c.beqz`/`c.bnez`, reach −256..+254) and `PseudoBR` (`c.j`, −2048..+2046). It starts every branch short, makes those whose target is out of range 4 bytes, and repeats until nothing changes. This overrides the predict option.
- With `-starbug-vliw-bundle-layout-verbose=1` the pass also prints its final hint offsets (`starbug-layout-final:`), so they can be checked against the binary.

Not handled (out of scope, unchanged): linker relaxation of calls (`auipc`+`jalr` → `jal`/`c.jal` at link time).

## Verification

Builds: `tools/build.sh off fix`. Both use the LLVM baseline flags (team Makefile + predict off, 2.9); `fix` adds the option.

| Check | Result |
| --- | --- |
| Regression: option off vs 2.9 baseline ELFs | disassembly identical **10/10** |
| LLVM unit test `starbug-vliw-packetizer.ll` (first run; FileCheck now built) | PASS on the pinned and the patched compiler |
| Bundle checker (candidate-4 rule), 10 CMSIS + 13 integer | 0 unsafe |
| Predicted hint offsets vs **object files** (`tools/check_offsets_obj.py`, `logs/offsets_obj.txt`) | off: 10 of 29 functions wrong in every benchmark; **fix: 0 of 29 in all 10** |
| Line-crossing bundles in the linked kernel functions (`tools/check_offsets.py`, `logs/straddles_linked.txt`) | fir 5 → **0**, lms 6 → **0**, biquad 0 → 0; dct4_2048 47 → 41, rfft512 53 → 41 |
| CMSIS on RTL (`logs/cycles.md`) | 9 PASS + dct4_512 FAIL (114 dB, the known clang failure); SNR equal to the baseline in all 10 |
| 13 integer kernels on RTL (`logs/int_cycles.md`) | checksums equal to clang scalar 13/13 |

Where offsets in linked functions are still wrong (dct4, rfft, `test_main`, `snr_f32`), the object file matches and the difference starts at a call (`R_RISCV_CALL_PLT` + `R_RISCV_RELAX`) that the linker shortens. That is the separate linker-relaxation item, which the team also lists.

## Performance (RTL `starbug`, cycles)

| | baseline (2.9) | fixpoint | change |
| --- | ---: | ---: | ---: |
| fir_n128 | 126,546 | 122,480 | −3.2% |
| fir_n1 | 2,179 | 2,177 | −0.1% |
| dct4_2048 / dct4_512 | 237,825 / 54,972 | 235,757 / 54,335 | −0.9% / −1.2% |
| rfft2048 / rfft512 | 89,155 / 23,775 | 88,363 / 23,640 | −0.9% / −0.6% |
| biquad, lms | | | ±1 cycle |
| **geomean, team method (GCC scalar on rv32gc)** | 1.402 (5) / 1.366 (10) | **1.416 / 1.376** | |
| geomean, same core (GCC scalar on starbug) | 1.638 / 1.583 | 1.655 / 1.594 | |
| LLVM / hand | 0.956 (5) / 0.974 (10) | 0.966 / 0.980 | |

For comparison, the pinned default (predict on) gives 1.387 (5) (2.7). The model beats both predict settings, so the trade-off between them is gone.

- fir_n128 gains 4,066 cycles, about 1 cycle per 8-tap iteration (4,096 iterations). 3.3 estimated ~2; the difference was not analysed.
- lms loses its 6 kernel straddles without a cycle change, so they are not on its hot path.
- Integer kernels: the `fix` ELFs are **identical** to the 3.5 runner-default builds (predict on). In these small kernels every compressible branch is in range, so "always 2 bytes" is already right. Cycles are unchanged (geomean 1.579 vs clang scalar).

## Conclusions

1. The fixed-point model makes the layout pass's offsets exact up to linker relaxation: 0 mismatching functions against the object files, against 10 of 29 before.
2. It removes the hot-loop straddle in fir and all kernel straddles in fir and lms. Geomean speedup 1.402 → 1.416 (5), 1.366 → 1.376 (10); LLVM/hand 0.956 → 0.966. No correctness change.
3. The rest of the team's straddle problem is linker relaxation of calls (dct4, rfft).
4. The option is off by default. To use it as the reference for later candidates, add `-mllvm -starbug-vliw-layout-branch-fixpoint=true`.

## Files

- `tools/build.sh`, `tools/check_offsets.py` (linked ELF), `tools/check_offsets_obj.py` (object files), `tools/compare_cycles.py`
- `runlist.txt` (10 CMSIS), `runlist_int.txt` (13 integer)
- `logs/`: `cycles.md`, `int_cycles.md`, `offsets_obj.txt`, `straddles_linked.txt`, `verify_{off,fix}.log`
- Builds, verbose compile logs and RTL logs: `build/experiments/2026-11-28-branch-fixpoint/` (not in git)

## Reproduce

```bash
source scripts/env.sh
E=experiments/2026-11-28-branch-fixpoint
B=build/experiments/2026-11-28-branch-fixpoint
$E/tools/build.sh off fix
scripts/run_bench.sh $E/runlist.txt $B/rtl -j 8
python3 $E/tools/compare_cycles.py $B/rtl/summary.tsv fixpoint
for v in off fix; do for d in $B/$v/embench_starbug/*/; do b=$(basename $d); [ -f $B/$v/logs/$b.log ] || continue
  echo "$v $b $(python3 $E/tools/check_offsets_obj.py $B/$v/logs/$b.log $d.build-starbug/*.o | tail -1)"
done; done
FFT=arm_cfft_f32,arm_rfft_fast_f32,arm_radix8_butterfly_f32,arm_bitreversal_32
for n in biquad_cascade_df2T_f32_sos3_n128:arm_biquad_cascade_df2T_f32 fir_f32_taps256_n128:arm_fir_f32 \
         lms_f32_taps256_n128:arm_lms_f32 dct4_2048_f32:arm_dct4_f32,$FFT rfft512_f32:$FFT; do
  b=${n%%:*}; f=${n#*:}
  for v in off fix; do echo "$b $v $(python3 $E/tools/check_offsets.py $B/$v/logs/$b.log \
    $B/$v/embench_starbug/$b/${b}_starbug.elf --funcs $f | tail -1)"; done
done                                                  # = logs/straddles_linked.txt
mkdir -p $B/team && cp -r compiler/starbug-llvm/bench compiler/starbug-llvm/tools $B/team/
(cd $B/team/bench && STARBUG_CC=$STARBUG_LLVM/bin/clang python3 run_bench.py --skip-sim \
   --backend-flags="-starbug-vliw-layout-branch-fixpoint=true" --out ../results_fix.json)
scripts/run_bench.sh $E/runlist_int.txt $B/rtl_int -j 8
```

Needs the LLVM build from branch `starbug-phase4` (the option is in `patches/llvm-project/0001-*`; `off` equals the pinned compiler). `compare_cycles.py` reads the committed summaries of `2026-11-28-embench` and `2026-11-28-coverage-ilp`.
Compare with `logs/cycles.md`, `logs/offsets_obj.txt` (first loop) and `logs/straddles_linked.txt` (second loop). The team runner's ELFs differ from the original ones only in debug-info paths; compare their disassembly (`objdump -d`). No script in `tools/` makes `logs/int_cycles.md`: its fixpoint column is the `cycles=` value of the `STARBUG_BENCH` lines in `$B/rtl_int/*.log`, and the other columns come from the 3.5 runner-default and clang scalar runs of `2026-11-28-validation-gaps`. These steps were rerun on 2026-12-13 and give the committed results.
