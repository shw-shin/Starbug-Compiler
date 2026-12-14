# 2026-11-28: Alias information before register allocation via runtime checks (plan 4.2, candidate 2)

English | [한국어](README.ko.md)

Candidate 1 (`experiments/2026-11-28-latency-sched/`) found what slows the lms update loop. The next tap's `x` load cannot move above the previous store to `w`, because `pState` and `pCoeffs` might overlap. With `restrict` (a source change), lms_n128 fell from 345,840 to 272,151 cycles. The team's no-alias options act after register allocation and give −0.1%.

Candidate 2 was redefined (user decision, 2026-11-28): first try LLVM's existing machinery (option A), and if that fails, write a loop-versioning pass (option B). **Option A worked; B was not needed.**

**Reference**: LLVM baseline + `-starbug-vliw-layout-branch-fixpoint=true` (= candidate 3 `fix` build, geomean 1.416 (5) / 1.376 (10)). Core: `starbug` RTL (Verilator).

## 1. Why LLVM's own runtime alias check never ran

The loop vectorizer already knows how to version a loop. It checks at runtime whether the arrays overlap, and runs a copy marked no-alias when they do not. On this core it never starts. `starbug-vliw` has no vector registers, and `RISCVTTIImpl::getMaxInterleaveFactor` returns 1 for scalar loops. `LoopVectorizePass::runImpl` then returns at once, silently (no remark). That is why `-force-vector-interleave` changed nothing in candidate 1.

When the gate is opened, a second rule remains. In `selectInterleaveCount`, "for any scalar loop that requires runtime checks … we are better off leaving this to the unroller". Upstream's assumption is that an unrolled scalar loop gains nothing from the check. On Starbug, the check is exactly what lets the pre-RA scheduler move loads above stores.

## 2. Change (`compiler/llvm-project`, branch `starbug-phase4`, commit `e5541f7f1fba`)

Backup: `patches/llvm-project/0002-*.patch`.

- New hidden option `-starbug-vliw-scalar-interleave=N`, default 0 (off). For Starbug VLIW only, `getMaxInterleaveFactor` returns N for scalar loops.
- New TTI hook `enableScalarInterleavingWithRuntimeChecks()`, default `false` for every target. RISC-V returns true for Starbug when the option is on. `LoopVectorize.cpp` then lets the cost model interleave scalar loops that need runtime pointer checks. This is a one-line condition; other targets are unaffected.
- Test `clang/test/CodeGen/RISCV/starbug-scalar-interleave.c`: off by default, off for `generic-rv32`, and on with `vector.memcheck` and `!alias.scope` in the interleaved copy. PASS; the existing packetizer test also PASS. It is a clang test because `opt` in this build aborts at start-up. The team's pass name and option name `starbug-vliw-bundle-layout` are registered twice. This is pre-existing, and it means no `opt`-based LLVM test can run with this fork.

With the option off, all 10 CMSIS binaries are identical to the reference (disassembly 10/10).

## 3. Correctness

- **Bundle checker** (candidate 4 rules): 0 unsafe in all 100 CMSIS builds, all 26 integer-kernel builds and all alias tests.
- **Overlap test** (`alias_test/`, `tools/build_alias_test.sh`). Three loops of the form `pb[i] += w*px[i]` (int32 and float) and `dst[i] = src[i]` are run with pointer shifts −9…16 and lengths 0…64. So is the real `arm_lms_f32` with `pCoeffs` placed inside the state buffer (9 offsets). Each result is compared bit for bit (lms: within 1e-4) with references compiled `optnone`. 485 cases.
  - RTL: `ref`, `ia4`, `il4`, `ia4-na`, `il4-na` all **485/485 pass**. The kernels are interleaved in every variant except `ref` (`logs/alias_test_remarks.txt`).
  - Negative control `lie`: the same kernels declared `restrict`, which is false here. It gives **35 failures**, so the test catches a reordering that ignores the overlap (`logs/alias_test_lie_failures.txt`).
- **CMSIS SNR**: all PASS except dct4_512, which fails in every build including the baseline (114 dB < 118, known clang issue).
  - Without FP reassociation (`-na` builds), every SNR equals its reference.
  - With the Makefile's `-ffast-math`, the vectorizer also splits some sums into 2–4 accumulators (candidate 6 territory). Three SNRs change: fir_n128 129 → 137, fir_n1 134 → exact, lms_n1 138 → 132 (threshold 80). The tight lms_n128 stays at 81.
- **Integer kernels**: checksums equal clang scalar, 13/13 in both variants.

## 4. Performance (RTL cycles)

Variants: `iaN` = option N, cost model chooses per loop; `ilN` = also `-force-vector-interleave=N` (every loop, crude); `-na` = add `-fno-associative-math` to separate the alias effect from multi-accumulator sums (base `ref-na`: geomean 1.420 / 1.378).

| | ref | ia4 (cost model) | il4 (forced) | ia4-na | il4-na |
| --- | ---: | ---: | ---: | ---: | ---: |
| lms_n128 | 345,840 | 259,940 (−24.8%) | 259,039 (−25.1%) | 278,237 (−19.5%) | 258,031 (−25.4%) |
| fir_n128 | 122,480 | 112,072 (−8.5%) | 106,550 (−13.0%) | 122,052 (−0.3%) | 111,944 (−8.6%) |
| dct4_512 | 54,335 | 51,889 (−4.5%) | 49,943 (−8.1%) | 51,889 | 49,943 |
| rfft512 | 23,640 | 23,601 (−0.2%) | 21,657 (−8.4%) | 23,601 | 21,657 |
| biquad_n128 | 3,134 | 3,134 | 3,134 | 3,083 | 3,083 |
| **geomean, team method (5)** | **1.416** | **1.540** | **1.596** | 1.499 | 1.587 |
| geomean (10) | 1.376 | 1.534 | 1.583 | 1.499 | 1.567 |
| LLVM / hand (5) | 0.966 | 1.051 | 1.089 | | |

Full tables: `logs/cycles_costmodel.md` (ia2/4/8), `logs/cycles_forced.md` (il2/4/8), `logs/cycles_na_*.md`.

- **lms beats hand scheduling** (295,351) in every variant. The update loop now loads 16 taps into 16 registers before the stores, the same shape as the `restrict` diagnostic.
- **The alias check alone** (`-na`): 1.420 → 1.499 with the cost model, 1.587 forced. The rest of `ia4`'s gain over `ia4-na` is split accumulators in fir/lms filter loops.
- **Cost model vs forced**: forcing also interleaves dct4/rfft loops that the cost model leaves alone, and gains 5–8% there. il8 loses on rfft512 (+3%), so more is not always better.
- **Integer kernels** (`logs/int_cycles.md`, geomean vs clang scalar, ref 1.579):
  - `ia4`: 1.577, all within ±4%;
  - `il4`: 1.665, but mixed: conv2d −40%, matmul −30%, sad +12%, fir +6%.
- Interleave 2, 4 or 8 under the cost model differ little (1.531 / 1.540 / 1.540).

## Conclusions

1. **Option A works**. A small TTI change opens LLVM's existing runtime alias check on Starbug, and the pre-RA scheduler then does the rest. No new pass was needed (option B not done).
2. **Correct by construction and by test**. The no-alias copy runs only when the arrays do not overlap. The overlap test passes on RTL in all variants, and fails when the overlap is hidden on purpose.
3. **The headline geomean rises from 1.416 to 1.540** (cost model, `ia4`), above hand scheduling (1.465). lms gains 25%. Integer kernels are unchanged. Forcing every loop gives 1.596 but mixed results on the integer kernels.
4. Suggested new reference for the remaining candidates: `ref` + `-starbug-vliw-scalar-interleave=4` (cost model). Not adopted yet; the user decides.

## Remaining

- The FP sums split by the vectorizer change rounding. This is allowed by the Makefile's `-ffast-math`, and every SNR still passes. Candidate 6 (multi-accumulator) overlaps with this.
- Why the cost model skips the dct4/rfft loops that forcing speeds up was not analysed.
- Pre-existing: `opt` aborts with this fork (duplicate `starbug-vliw-bundle-layout` registration).
- Server Questa cross-check not done.

## Files

- `tools/build.sh` (variants `ref`, `ilN`, `iaN`, suffix `-na`), `tools/build_alias_test.sh` (also `lie`), `tools/int_table.py`
- `alias_test/` (`test_main.c`, `Makefile`): overlap correctness test, built inside a copy of the embench tree
- `runlist*.txt`
- `logs/`: cycle tables, `int_cycles.md`, `alias_test_*`, `verify_*.log`
- Builds and RTL logs: `build/experiments/2026-11-28-alias-versioning/` (not in git)

## Reproduce

**Run first**: `2026-11-28-branch-fixpoint` (reference runs in `rtl/`, `rtl_int/`) and `2026-11-28-validation-gaps` (clang scalar runs in `verilator_int/`). Their outputs under `build/experiments/` are inputs here.

```bash
source scripts/env.sh
E=experiments/2026-11-28-alias-versioning
$E/tools/build.sh ref ia2 ia4 ia8 il2 il4 il8 ref-na ia4-na il4-na
scripts/run_bench.sh $E/runlist_ia.txt build/experiments/2026-11-28-alias-versioning/rtl_ia -j 8
python3 experiments/2026-11-28-latency-sched/tools/tune_table.py build/experiments/2026-11-28-alias-versioning/rtl_ia/summary.tsv ia2 ia4 ia8 > $E/logs/cycles_costmodel.md
python3 experiments/2026-11-28-latency-sched/tools/tune_table.py build/experiments/2026-11-28-alias-versioning/rtl_ia/summary.tsv ia4-na > $E/logs/cycles_na_costmodel.md
scripts/run_bench.sh $E/runlist.txt build/experiments/2026-11-28-alias-versioning/rtl -j 8
python3 experiments/2026-11-28-latency-sched/tools/tune_table.py build/experiments/2026-11-28-alias-versioning/rtl/summary.tsv il2 il4 il8 > $E/logs/cycles_forced.md
scripts/run_bench.sh $E/runlist_na.txt build/experiments/2026-11-28-alias-versioning/rtl_na -j 8
python3 experiments/2026-11-28-latency-sched/tools/tune_table.py build/experiments/2026-11-28-alias-versioning/rtl_na/summary.tsv ref-na il4-na > $E/logs/cycles_na_forced.md
$E/tools/build_alias_test.sh ref ia4 il4 ia4-na il4-na lie
scripts/run_bench.sh $E/runlist_alias_test.txt build/experiments/2026-11-28-alias-versioning/rtl_alias_test -j 6        # summary.tsv = logs/alias_test_rtl.tsv
grep -hE '^FAIL|^alias_test:' build/experiments/2026-11-28-alias-versioning/rtl_alias_test/starbug__lie__*.log > $E/logs/alias_test_lie_failures.txt
for v in ref ia4 il4 ia4-na il4-na lie; do echo "== $v"; grep 'test_main.c.*remark:' build/experiments/2026-11-28-alias-versioning/alias_test/$v/build.log; done > $E/logs/alias_test_remarks.txt
T=build/experiments/2026-11-28-alias-versioning/team
mkdir -p $T && cp -r compiler/starbug-llvm/bench compiler/starbug-llvm/tools $T/
for v in ia4 il4; do
  F="-starbug-vliw-layout-branch-fixpoint=true -starbug-vliw-scalar-interleave=4"
  [[ $v == il4 ]] && F="$F -force-vector-interleave=4"
  (cd $T/bench && rm -rf build && STARBUG_CC=$STARBUG_LLVM/bin/clang python3 run_bench.py --skip-sim \
     --backend-flags="$F" --out ../results_$v.json > ../build_$v.log 2>&1 && rm -rf ../build_$v && mv build ../build_$v)
done
scripts/run_bench.sh $E/runlist_int.txt build/experiments/2026-11-28-alias-versioning/rtl_int -j 8
python3 $E/tools/int_table.py build/experiments/2026-11-28-alias-versioning/rtl_int ia4 il4
```

Needs the LLVM build from branch `starbug-phase4` (patch `0002`). `tune_table.py` and `int_table.py` take the reference from `build/experiments/2026-11-28-branch-fixpoint/` (`rtl/`, `rtl_int/`; run that experiment first) and `int_table.py` the clang scalar runs from `build/experiments/2026-11-28-validation-gaps/verilator_int/`.
Compare with `logs/cycles_*.md`, `logs/int_cycles.md`, `logs/alias_test_rtl.tsv` and `logs/verify_*.log`. The integer-kernel loop is the one used originally (recovered from the work log); the runner writes its ELFs to `bench/build/`, which the loop moves to `build_<variant>/` for `runlist_int.txt`. These steps were rerun on 2026-12-13 and give the committed results.
