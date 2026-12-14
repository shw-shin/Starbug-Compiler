# Phase 1 detailed report: reproducing and verifying the Starbug hardware in Verilator

English | [한국어](phase1-verilator-report.ko.md)

Written: 2026-11-27 · Updated: 2026-11-28 (added the 1.10 Questa cross-check) · Scope: plan 1.1–1.10 ([`plan.md`](plan.md)). Phase 1 complete.
Short version: [`phase1-summary.md`](phase1-summary.md). This document records all evidence, numbers and sources so that a later report can describe **the team's earlier documents** and **this reproduction** side by side.

Labels: **[Team]** = claim in a Starbug team document, **[Repro]** = measured in this work, **[Interp]** = judgment made in this work.

---

## 1. Purpose and scope

The goal of phase 1 of the ELEC554 project was to "reproduce the Starbug hardware", specifically:

1. Make the team's published RTL (a cvw fork) simulate in a local environment.
2. Check the team's claims about hardware behavior (parallel bundle issue, bundle-rejection conditions, ...) by measurement.
3. Reproduce the speedups of the hand-scheduled integer benchmarks (dp, fir, fft) and compare with the team's figures.

The compiler (LLVM) is reproduced in phase 2 and analyzed in phase 3.

## 2. What was reproduced, and the environment

### 2.1 Sources

| Component | Repository · branch | Pinned commit | Note |
| --- | --- | --- | --- |
| RTL | `rvru/cvw` `lm/fp` | `a3daf96b4` (local tag `lock-base`) | Same version as named in starbug-llvm `docs/paper/07-reproduction.md` |
| Benchmarks | `leomarek/starbug-benchmarks` (cvw submodule `examples/C/starbug_benchmarks`) | `56535e3` | |
| Team reports | `leomarek/starbug-fp-docs` | `d296b57` | Writeup 594 (2026-03), midterm report (2026-10) |
| Collected documents | `docs/collected/` | | CASS extended abstract (2026-01-27), RISC-V Summit Europe 2026 abstract and poster |

### 2.2 Tools and machine

| Item | Value |
| --- | --- |
| Machine | WSL2 (Ubuntu 22.04), 20 cores, 31 GB RAM |
| GCC | riscv-gnu-toolchain `23863c2`, `riscv64-unknown-elf-gcc (g04696df09) 14.2.0` |
| Spike | 1.1.1-dev (`4c870d0`) |
| Verilator | 5.036 |
| Environment | `source scripts/env.sh` (replaces the `/opt/riscv`, `/rs23/...` paths hardcoded in cvw `setup.sh`) |

**[Repro]** The headers of the team's hand-scheduled `.S` files say `GCC: (g04696df09) 14.2.0`, the **same build** as the GCC installed here. Code placement (whether bundles cross an I-cache line) is therefore likely the same as in the team's environment. The GCC version the team used to build the benchmark ELFs is not documented (only `hello_rv32i.elf` shows GCC 11.1.0).

### 2.3 Choice of simulator

**[Team]** The midterm report (2026-10) states that cycles are `mcycle` "from full-RTL **Questa** simulation" (§II "Verification and Evaluation"). The benchmark runners (`fft/run_wsim_bench.sh`, `embench_starbug/run_questa_vliw.py`) are also fixed to `--sim questa`.

**[Repro]** Questa is not available locally, so the reproduction used Verilator. The same ELFs were later run on Questa Sim-64 2023.2 on the Rice server <rice-server> as a cross-check (4.8, 1.10). The results match down to cycles, so the Verilator numbers in this document are also Questa numbers.

## 3. What the team's documents claim within the phase 1 scope

| # | Claim | Source (date) |
| --- | --- | --- |
| C1 | The design was "verified using Questa and Verilator" | CASS extended abstract §II.C (2026-01-27), RISC-V Summit Europe 2026 abstract (talk 2026-06) |
| C2 | 4-wide bundles issue in parallel; integer RF 8R/4W | Midterm report §II.A |
| C3 | Bundle rejection: N>4, bundle crosses a 64 B I-cache line, branch target inside a bundle. When rejected, the hint is a NOP and the members run in order | Midterm report §II.A, `starbug-llvm/docs/HARDWARE_CONTRACT.md` §5 |
| C4 | No interlock: intra-bundle RAW/WAW or worker-lane memory ops silently give wrong results | Midterm report §II.A, Table I |
| C5 | Only lane 0 does memory, branches, CSR; one memory op per bundle | Midterm report §II.A, poster |
| C6 | Hand-scheduled integer kernel speedups: Dot Product 1.51×, FIR 1.38×, FFT 1.22× | Writeup 594 PDF Fig. 1 (2026-03-13) |
| C7 | "Hand-scheduled integer kernels ran 1.24–1.51× faster than scalar code" | Midterm report introduction (2026-10) |
| C8 | "38% geomean speedup … across three key DSP benchmarks" | RISC-V Summit Europe 2026 poster |
| C9 | "speedup ranging from 1.5–4x" (preliminary simulator measurements) | CASS extended abstract §III.A (2026-01) |
| C10 | Compressed (16-bit) instructions supported inside bundles | Midterm report §II.A, `HARDWARE_CONTRACT.md` §5 |

**Caveats on sources**:
- The C6 numbers appear only in the PDF. The LaTeX source in the same repository (`EuCAP2016_template.tex:139-146`, uploaded the same day as the PDF) looks like an earlier draft: it calls the same figure "placeholders" and lists FFT as "expected 1.5". The PDF does not use the word "placeholder". Neither document gives **the measurement method (simulator, data size, cold/warm, baseline)**.
- C7's lower bound 1.24 differs from C6's FFT 1.22; its source is not given.
- C8's 38% does not exactly match either the geometric mean (1.365, i.e. 36.5%) or the arithmetic mean (1.37) of the three C6 values.
- C9 only says "simulator measurements"; given the date (2026-01) it is probably from MPACT. The MPACT logs (`rvr-starbug`, summarized in `notes/starbug-summary.md`) record about 1.18× for FIR and about an 11–14% reduction for dp.

## 4. Reproduction

### 4.1 Spike baseline (1.1)

`examples/C/forwarding_probe` (36 cases comparing bundle results to in-order expected values) was built with `-march=rv32gc -O0` and run on Spike. **[Repro]** 0/36 failed. The basic premise of binary compatibility (the hint is a NOP on non-Starbug cores) holds.

### 4.2 Verilator build failure and fix (1.2, 1.3)

**[Repro]** `wsim rv32gc --sim verilator` failed at build time on the original RTL (7 errors). All three causes come from Starbug commits, not upstream cvw.

| Cause | Location | Introduced by | Fix |
| --- | --- | --- | --- |
| Output port `ReadDataLine` declared again as an internal `logic` ("Duplicate declaration") | `src/cache/cache.sv:79` | `78c66588e` (2026-01-24, "first bundles work in parallel but only with one load") | remove it from line 79 |
| Testbench wrapper points at the old register-file hierarchy (`dut.core.ieu.dp.regf`, `dut.core.fpu.fpu.fregfile`); it sits in a disabled generate block, but Verilator resolves all hierarchical names | `testbench/common/rvvitbwrapper.sv:90-100` | widened RFs appear in `55ee0b524` (2025-12-15, integer) and `93eb1c3d8` (2026-08-30, FP) | point at the lane-0 write ports (`regfile_widened.a3/we3/wd3`, `fregfile_widened.wa_0/we0/wd_0`) |
| 10 lint warnings fatal by default: `PINMISSING` ×7 (unconnected `PCSrcE`, `IEUAdrE` on lane 1–3 `ieu`, cache `ReadDataLine` in `lsu`), `WIDTHEXPAND/WIDTHTRUNC` ×3 (`uncore/ram_ahb.sv:45`, `rom_ahb.sv:43`) | several | | `NONPROF="--stats -Wno-fatal"` (`scripts/env.sh`). `make OPT=…` is not used: it reaches the generated C++ make and g++ rejects it |

The fix is committed on the local cvw branch `starbug-verilator` (from `lock-base`) as `db201dcc6` and backed up as `patches/cvw/0001-Fix-Verilator-build-of-the-Starbug-core.patch`. It was first checked in a scratch copy (`experiments/2026-11-25-env-validation/`) and applied to the real path after approval.

**[Interp]** On C1 ("verified using Questa and Verilator"): RTL from `78c66588e` (2026-01-24) onward does not build in Verilator without changes, and neither does the pinned version (`a3daf96b4`, after 2026-08). Whether earlier versions built in Verilator was not tested. So C1 **does not hold for the current public version, at least**.

### 4.3 Probes on Verilator (1.4–1.6)

| ELF | Config | Result | Simulated time |
| --- | --- | --- | --- |
| `forwarding_probe` (rv32gc, `-O0`) | rv32gc | 0/36 failed | 11 µs |
| `forwarding_probe` | starbug | 0/36 failed | 11 µs |
| `fp_vliw_probe` (rv32imafc_zicsr, `-O0`) | Spike | 0/38 failed | |
| `fp_vliw_probe` | starbug | 0/38 failed | 15 µs |
| `fp_vliw_probe` | rv32gc (control) | 0/38 failed | 15 µs |

Record: `experiments/2026-11-27-verilator-real-path/`. Every build showed only the 10 lint warnings above.

**[Interp]** These probes compare bundle results against **in-order expected values**. A pass therefore only means "running as bundles gives the same results", not "the bundles were actually issued in parallel". They would also pass if the hardware rejected the bundles and ran them in order. Section 4.4 checks this.

### 4.4 Observing whether bundles are accepted (first half of 1.9)

**Method**: the RTL already has a debug output, `wsim … --args "+STARBUG_VLIW_DEBUG"` (`src/wally/wallypipelinedcore.sv:231-260`), which prints `STARBUGDBG D valid=… i0..i3=…` while a bundle is in Decode. The script `experiments/2026-11-27-bundle-issue/tools/bundle_trace.py` matches these lines to each hint (`c.li zero,N`) and its N following instructions in the objdump.

**Method issues and fixes**:
- At first many bundles showed as "not seen". The RTL expands 16-bit members to 32 bits before Decode (`4f05` → `00100f13`). Fixed by adding an RV32C expander to the script. This is also the measured confirmation of C10 (compressed members).
- Console characters appear a few cycles after the pipeline events, so attribution between adjacent cases can shift. Cross-checked with a per-bundle count independent of case boundaries (`--global`).

**[Repro]** Of the 39 static hints in `forwarding_probe`, **only 27** were seen as bundles in Decode. **All 12** not seen have hint + members crossing a 64 B I-cache line. Every bundle that fits in its line was accepted; no exceptions. The loop cases (`snippet_shape_loop16_*`) were rejected on all 16 iterations.

**[Interp]** This confirms C3's line-crossing condition by measurement. It also shows that `forwarding_probe`, in our build, does not actually exercise about a third of its bundles yet still passes. If the team used the same GCC (2.2), the same was probably true in their build.

### 4.5 Is a NOP needed between bundles, and is issue parallel? (second half of 1.9)

All two-bundle cases in `forwarding_probe` have a `nop` between the bundles, so they cannot answer this. A new probe was written (`experiments/2026-11-27-bundle-issue/bundle_gap_probe/`; workspace cvw untouched).

**Design**: bundle A (`t0+=a2, t1+=a3, t2^=a4, t3+=a5`) and bundle B (`a2+=t1, a3+=t2, a4+=t3, a5+=t0`); every lane of B reads a lane result of the immediately preceding A. Loop body 64 B aligned and shorter than 64 B (no line crossing), size fixed with `norvc`. Results are checked against an in-order C model; cycles per iteration = (mcycle(72 iters) − mcycle(8 iters)) / 64.

| Variant | Spike instrs/iter | rv32gc cycles/iter | starbug cycles/iter | Correct |
| --- | --- | --- | --- | --- |
| Bundles A, B back to back | 12 | 12.18 | **6.00** | all 3 |
| `nop` (4 B) between | 13 | 13.18 | 7.00 | all 3 |
| `c.nop` (2 B) between | 13 | 13.18 | 7.00 | all 3 |
| Scalar (no hints) | 10 | 10.15 | 12.00 | all 3 |
| Back to back + B lane 0 does `sw` of A's lane-3 result | 12 | 12.18 | **6.00** | all 3 |
| Scalar version of the above | 10 | 10.03 | 12.00 | all 3 |

**[Repro]**
- **No NOP is needed** between consecutive bundles. Cross-bundle RAW on every lane (including store data) is forwarded immediately. Adding a NOP costs one cycle per iteration.
- 12 instructions (including 2 hints) take 6 cycles → hint A, bundle A, hint B, bundle B, `addi`, `bnez`, one cycle each. **Bundles really issue in parallel, and the hint itself costs a cycle.** This matches the comment in LLVM `StarbugVLIWBundleLayout.cpp` ("core still fetches and retires the two-byte hint as a NOP"). **Correction (2026-11-28, plan 3.3)**: wrong. The 6 cycles are bundle A, bundle B, `addi`, `bnez` plus the 2-cycle taken-branch penalty (the scalar loop is 10 instructions + 2 = 12); an *accepted* bundle's hint costs no cycle, because the fetch unit takes the hint and its members in one fetch. Only a *declined* hint runs as a 1-cycle NOP. Evidence: `experiments/2026-11-28-kernel-bottlenecks/`.
- The same scalar loop takes 12 cycles on starbug and 10 on rv32gc. The cause is the configuration: `BPRED_SUPPORTED = 0` in `config/starbug/config.vh` (rv32gc: 1), about 2 cycles lost per branch.

**[Interp]** C2 (parallel issue) is confirmed in cycles. The NOP-between-bundles question was not addressed in the team documents (the summary listed it as "unverified"); it is now answered: not needed. Branch prediction being off is not mentioned in the team documents; speedup numbers depend heavily on which core the scalar baseline runs on.

### 4.6 Hand-scheduled integer benchmarks (1.7)

**Build**: the team's script (`run_wsim_bench.sh`) runs `make clean` and uses only Questa. `experiments/2026-11-27-handsched-bench/tools/build.sh` runs the same gcc command as each Makefile's `*-wally` target (`-O2 rv32gc`, `common/crt.S` + `test.ld`) outside the work tree (`build/`). Sources are the Makefile defaults: dp `dp_vliw_basic.S`, fir `fir_filter_vliw_unrolled.S`, fft `fft_vliw_cordic.S`. Data sizes from each `data.S`: dp 32, fir 32 samples × 5 taps, fft 32 points.

**Measurement**: the drivers do not measure cycles, and fir does not print results. To avoid editing sources, a wrapper (`tools/kernel_wrap.c`) is linked **last** via `-Wl,--wrap=<kernel>`; it prints `mcycle`, `minstret` and an FNV-1a checksum of the output buffer around each kernel call. The kernel address was checked to be the same with the wrapper (all `0x800001c6`), since moving bundles changes line crossing. dp and fft are called only once by their drivers, which mixes in cold I-cache cost, so a warm mode (`-DKW_WARM`) runs the kernel once more before the first call. fir is called 128 times; calls 2+ are warm.

**Correctness [Repro]**: scalar and VLIW output checksums match on both Spike and starbug RTL (dp `b123a6e7`, fir `e5598959`, fft `8a1cfc11`).

**Cycles [Repro]** (starbug RTL, one kernel call, empty-function cycles subtracted):

| Kernel | Condition | Scalar | VLIW | Empty | Speedup | [Team] C6 |
| --- | --- | --- | --- | --- | --- | --- |
| dp | cold | 489 | 430 | 26 | 1.146× | |
| dp | warm | 368 | 255 | 13 | **1.467×** | 1.51× |
| fir | first call (cold) | 2798 | 2237 | 26 | 1.254× | |
| fir | calls 2–128 (warm) | 2600 | 1895 | 8 | **1.374×** | 1.38× |
| fft | cold | 18620 | 15436 | 26 | 1.207× | |
| fft | warm | 18078 | 14462 | 12 | **1.250×** | 1.22× |
| Geomean | warm | | | | **1.361×** | 1.365× (computed from C6) |
| Geomean | cold | | | | 1.201× | |

**Bundle observation [Repro]**:

| Kernel | Static hints | Hints crossing a line | Seen in Decode | Executed hints that cross a line (Spike dynamic count) |
| --- | --- | --- | --- | --- |
| dp | 8 | 2 | 6 | 16/64 (25.0%) |
| fir | 22 | 1 | 21 | 2,176/31,104 (7.0%) |
| fft | 50 | 9 | 41 | 312/1,546 (20.2%) |

As in 4.4, exactly the line-crossing bundles were rejected.

**[Interp]**
- The warm numbers match C6 well (each within 3%, geomean 1.361 vs 1.365). The cold numbers differ a lot for dp (1.15 vs 1.51). C6's conditions are not documented, so which one the team measured cannot be stated, but **measured warm, against a scalar baseline on the same core**, the team's figures are reproduced.
- C7's lower bound of 1.24 is close to our cold fir (1.25) or fft (1.21), but without a source it cannot be matched.
- C9's "1.5–4x" is well beyond the RTL range measured here (1.15–1.47×). It looks like a preliminary MPACT figure and is not reproduced on RTL.
- The share of bundles rejected for line crossing (7–25% of executed hints) **is not the same as a cycle loss**. The midterm report §IV says an estimate that "line-crossing bundles cost FIR 20% of runtime" was wrong: removing most of them gained only 0.34%. Here only the rejection share was measured, not the cycle cost.

### 4.7 Configuration comparison (1.8)

**[Repro]** The old copy saved on D: (`reference/Ref_Leo-Marek/cvw-main/config/starbug/config.vh`) is byte-identical to the file at cvw commit `0d0b1da22` (2025-11-20, "clean up ifu vliw support") (git blob comparison). It differs from the pinned version (`lm/fp`) only in six FP settings: `F/D/Q/ZFH/ZFA/ZCF_SUPPORTED` 0 → 1, commit `93eb1c3d8` (2026-08-30, "Enable floating point on the STARBUG worker lanes"). Integer settings (caches, lanes, `BPRED_SUPPORTED = 0`) are the same.

Differences between the starbug and rv32gc configs (seen in 1.9): `BPRED_SUPPORTED` 0 vs 1, `Q_SUPPORTED` 1 vs 0, `ZCD_SUPPORTED` 0 vs 1, `STARBUG_SUPPORTED` 1 vs 0.

**[Interp]** With `Q_SUPPORTED = 1`, `FLEN = 128` even on RV32 (`config/shared/config-shared.vh:68`): the FP register file is 128 bits wide, while the benchmarks use only single precision. This matters when reading the team's FPGA area figure (poster: 33.1% LUT increase). The midterm report §IV also notes that the area figures "appear to compare integer-only and FP-enabled STARBUG" and plans to re-synthesize.

### 4.8 Cross-check on server Questa (1.10)

**Method**: Claude cannot access the server, so a self-contained package (2.7 MB) was built and the user ran it on the Rice server <rice-server> (RHEL8). Details: `experiments/2026-11-27-questa-crosscheck/`.

| Item | Contents |
| --- | --- |
| Questa | Questa Sim-64 2023.2 (2023.04), `/clear/apps/elec8/bin`, license via `LM_LICENSE_FILE` |
| RTL | A = original `lock-base` (`a3daf96b4`), B = fixed `starbug-verilator` (`db201dcc6`); they differ only in `cache.sv` and `rvvitbwrapper.sv` |
| Compile | once per config, with the same `vlog`/`vopt` options as `wally.do` (`compile.do`) |
| Runs | starbug config: 18 ELFs + 1 debug run; rv32gc config: 3 probes; for both A and B. 44 runs, 30 minutes (2026-11-27 23:08–23:38) |
| Baseline | the same ELF files on local Verilator (B), same list (`verilator-baseline/`); matches the 1.7 numbers |

Acceptance criteria were fixed before the run: A and B must be identical (the fix does not change behavior); B on Questa and Verilator must match in pass/fail and checksums (cycles expected to match too).

**[Repro] Results** (`compare.txt`, `tools/compare.py`):

| Comparison | Result |
| --- | --- |
| Program result lines (probe per-case and summary lines, `bundle_gap_probe` cycles per iteration, kernel `mcycle`/`minstret`/checksum) | all 21 runs **A = B = Verilator** |
| End time | A and B equal to the ns (e.g. `forwarding_probe` 10,816,890). Verilator's printed value (us, rounded) equals Questa's value / 10⁶ in every run, consistent with the untimescaled testbench being read as ns by Questa and ps by Verilator |
| `forwarding_probe` debug D lines (bundles accepted in Decode) | 87 lines, **A = B = Verilator** |
| Questa compile | 0 errors for A and B. A has one extra warning: `cache.sv(79): Port 'ReadDataLine' already declared in this scope (vlog-2248)`. Warnings for unconnected `PCSrcE`/`IEUAdrE` on lanes 1–3 (vopt-2718) appear for both, the same as Verilator's `PINMISSING` |

**[Interp]**
- The Verilator fix (1.3) **does not change behavior** (A = B, down to cycles).
- Local Verilator results **match Questa cycle for cycle**, so all phase 1 Verilator numbers also hold on the team's simulator (Questa).
- The `cache.sv` duplicate declaration that Verilator rejects as an error is only a **warning** in Questa, which explains how a Questa-only team could miss it (links to C1).

## 5. Claims vs reproduction

| # | Claim | Verdict | Evidence |
| --- | --- | --- | --- |
| C1 | Verified in Questa and Verilator | **The Verilator part does not hold for the current public version** | RTL after 2026-01-24 does not build in Verilator without changes (4.2); in Questa it only warns and works (4.8) |
| C2 | 4-wide parallel issue | **Confirmed** | 12 instructions in 6 cycles; cross-bundle RAW forwarded on lanes 0–3 (4.5) |
| C3 | Bundle rejected and run in order if it crosses a line | **Confirmed** (line condition) | Rejected bundles = line-crossing bundles, no exceptions (4.4, 4.6). N>4 and branch-target conditions not tested |
| C4 | No interlock | Not tested | No experiment deliberately put RAW inside a bundle |
| C5 | Memory only in lane 0, one per bundle | Indirectly confirmed | Bundles with a lane-0 `sw` work (4.5). Worker-lane memory ops being ignored not tested |
| C6 | dp 1.51 / fir 1.38 / fft 1.22 | **Reproduced under warm conditions** | 1.467 / 1.374 / 1.250, geomean 1.361 vs 1.365 (4.6) |
| C7 | 1.24–1.51× | Partly consistent | Upper bound close to warm dp; lower bound 1.24 of unknown origin |
| C8 | 38% geomean | Approximately | Warm geomean 36.1% |
| C9 | 1.5–4× | **Not reproduced on RTL** | RTL maximum 1.47× |
| C10 | Compressed members supported | **Confirmed** | Expanded to 32 bits before Decode (4.4) |

## 6. Facts not in the team documents (newly established)

| Fact | Meaning | Evidence |
| --- | --- | --- |
| No NOP needed between consecutive bundles | The compiler may place bundles back to back | 4.5 |
| ~~The hint itself costs a cycle~~ **Corrected in 3.3**: an accepted bundle's hint is free; a declined one costs a cycle | ~~Bundles with 1–2 members gain little or nothing~~ A 2-member bundle saves a cycle | 4.5, 3.3 |
| Branch prediction is off in the starbug config (`BPRED_SUPPORTED = 0`) | Measure the scalar baseline on the same starbug core; comparing with rv32gc changes the numbers | 4.5 |
| On starbug `minstret` does not count worker-lane retirements | Do not compute IPC from `minstret` (dp VLIW: 270 instructions on Spike, `minstret` 184) | 4.6 |
| A third of `forwarding_probe` bundles are not exercised due to line crossing | A passing correctness probe is not evidence of bundle behavior | 4.4 |
| `Q_SUPPORTED = 1` → `FLEN = 128` | Affects area interpretation | 4.7 |
| Cause and date of the Verilator build failure | Counter-evidence to C1; a barrier to reproduction | 4.2 |
| The Verilator model is ELF-independent | `wsim` rebuilds the same model per ELF (~40 s, 240 MB); building once and reusing it via `+ElfFile` works (checked) | plan 2.5 |

## 7. Limits and threats to validity

1. ~~Only Verilator was used.~~ **Resolved (1.10)**: the same ELFs run on Questa 2023.2 with the original (A) and fixed (B) RTL match Verilator down to cycles (4.8). The unconnected-pin warnings appear in Questa too, with the same content. Remaining gap: whether Questa 2023.2 is the version the team used cannot be checked (the team documents give no version). There is no way to check it, so it is accepted as a limit (decided 2026-11-28).
2. **Data sizes are small** (32 elements). Whether the team used the same sizes is unknown; the MPACT logs used length 8192.
3. **Results depend strongly on cold vs warm** (dp 1.15 vs 1.47). A report must always state the condition.
4. **Wrapper overhead** is corrected by subtracting empty-function cycles (8–26 cycles).
5. **The cycle cost of line crossing was not measured**, only the rejection share.
6. **Untested hardware behavior**: N>4 hints, branch target inside a bundle, wrong results from intra-bundle RAW/WAW, worker-lane memory ops being ignored, PC seen by AUIPC/JAL/branches inside bundles, lane 1–3 div/rem stalls (3.4).
7. **FP was tested with a probe only.** FP kernel performance is measured in phase 2.

## 8. How to reproduce

```bash
cd ~/Starbug
source scripts/env.sh                        # includes NONPROF="--stats -Wno-fatal"
git -C hw/cvw switch starbug-verilator       # or: switch -c … lock-base && git am patches/cvw/*.patch

# 1.4–1.6
cd hw/cvw
wsim rv32gc  --elf examples/C/forwarding_probe/forwarding_probe.elf --sim verilator
wsim starbug --elf examples/C/forwarding_probe/forwarding_probe.elf --sim verilator
make -C examples/C/fp_vliw_probe
wsim starbug --elf examples/C/fp_vliw_probe/fp_vliw_probe.elf --sim verilator

# 1.9 bundle observation and the bundle-gap probe
wsim starbug --elf examples/C/forwarding_probe/forwarding_probe.elf --sim verilator --args "+STARBUG_VLIW_DEBUG" > /tmp/dbg.log
riscv64-unknown-elf-objdump -d examples/C/forwarding_probe/forwarding_probe.elf > /tmp/fp.dis
python3 ../../experiments/2026-11-27-bundle-issue/tools/bundle_trace.py /tmp/dbg.log /tmp/fp.dis --global
make -C ../../experiments/2026-11-27-bundle-issue/bundle_gap_probe
wsim starbug --elf ../../experiments/2026-11-27-bundle-issue/bundle_gap_probe/bundle_gap_probe.elf --sim verilator

# 1.7 hand-scheduled benchmarks
../../experiments/2026-11-27-handsched-bench/tools/build.sh
wsim starbug --elf ../../build/experiments/2026-11-27-handsched-bench/fir/fir_test_vliw_wally_kw.elf --sim verilator
```

## 9. Key statements for a report (with evidence)

- The published Starbug RTL (`rvru/cvw@lm/fp`, `a3daf96b`) does not build in Verilator as is, because Starbug commits from January 2026 onward introduced code that only Questa accepts; two file fixes and relaxed lint warnings resolve it. (4.2)
- Correctness probes that compare bundle results with in-order expected values pass even when bundles are rejected. In `forwarding_probe`, 31% (12/39) of bundles crossed a 64 B I-cache line and were rejected, yet the probe passed. Bundle behavior must be checked by observing Decode or by cycles. (4.3, 4.4)
- The hardware needs no NOP between consecutive bundles and forwards cross-bundle RAW on every lane immediately. ~~The hint costs one cycle.~~ (Corrected in 3.3: an accepted bundle's hint costs no cycle.) (4.5)
- The starbug configuration has branch prediction disabled, so the same scalar loop is 20% slower than on rv32gc (12 vs 10 cycles). Speedups must be measured against a scalar baseline on the same core. (4.5)
- On RTL with a warm I-cache, the hand-scheduled integer kernels run 1.47× (dp), 1.37× (fir) and 1.25× (fft) faster (geomean 1.36×), reproducing the team's reported 1.51/1.38/1.22× (1.37×). Cold, they are 1.15/1.25/1.21× (1.20×). (4.6)
- Local Verilator results match Questa 2023.2 on the Rice server cycle for cycle, and Questa results before and after the Verilator fix are identical: the fix does not change behavior, and the reproduced numbers hold on the team's simulator too. The duplicate declaration Verilator rejects is only a warning in Questa. (4.8)
- The measurement conditions behind the team's integer speedup figures are not documented, and the LaTeX source in the same repository keeps a draft that labels them "placeholders". (3)
- The early abstract's "1.5–4×" is not reproduced on RTL and appears to be a preliminary MPACT figure. (3, 4.6)

## 10. Where things are

| Kind | Location |
| --- | --- |
| Experiment records | `experiments/2026-11-25-env-validation/`, `experiments/2026-11-27-verilator-real-path/`, `experiments/2026-11-27-bundle-issue/`, `experiments/2026-11-27-handsched-bench/`, `experiments/2026-11-27-questa-crosscheck/` |
| cvw fix | `hw/cvw` branch `starbug-verilator` (`db201dcc6`), `patches/cvw/` |
| Team documents | `docs/starbug-fp-docs/` (Writeup 594 PDF and LaTeX, midterm report), `docs/collected/` (CASS, Summit Europe 2026) |
| Hardware contract | `compiler/starbug-llvm/docs/HARDWARE_CONTRACT.md` |
| Large logs (not in git) | `build/experiments/2026-11-27-bundle-issue/`, `build/experiments/2026-11-27-handsched-bench/` |
