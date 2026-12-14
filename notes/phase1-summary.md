# Phase 1 summary: reproducing the Starbug hardware (cvw RTL)

English | [한국어](phase1-summary.ko.md)

Written: 2026-11-27 · Status: **complete** (including 1.10, the server Questa cross-check, 2026-11-28). Detailed report with all evidence, sources and a claim-by-claim comparison with the team's documents: [`phase1-verilator-report.md`](phase1-verilator-report.md). Per-task details in the phase 1 table of [`plan.md`](plan.md); experiment records in the dated folders under `experiments/`.

## 1. Bottom line

- The Starbug RTL (`rvru/cvw@lm/fp`, `a3daf96b`) **now runs locally in Verilator**. The original does not build in Verilator, so two files were fixed (the team used only Questa). On server Questa 2023.2, results before and after the fix and from Verilator are **identical down to cycles**: the fix does not change behavior and the Verilator numbers equal Questa's.
- Bundles **really issue in parallel**. **No NOP is needed** between consecutive bundles.
- The hand-scheduled integer benchmarks **give correct results** on RTL, and the warm-cache speedups **match the team's figures** (dp 1.47×, fir 1.37×, fft 1.25× vs 1.51/1.38/1.22).
- **Bundles that cross a 64 B I-cache line silently run in order.** This applies to 7–25% of executed hints in the benchmarks (cycle cost not measured), and correctness tests do not show it.

## 2. Results by task

| # | Task | Result | Record |
| --- | --- | --- | --- |
| 1.1 | `forwarding_probe` on Spike | 0/36 failed | `experiments/2026-11-25-env-validation/` |
| 1.2 | Why Verilator fails to build | duplicate declaration at `cache.sv:79`, old register-file paths in `rvvitbwrapper.sv`, 10 lint warnings fatal | same |
| 1.3 | Apply the fix | local cvw branch `starbug-verilator` commit `db201dcc6`, `patches/cvw/`, `NONPROF="--stats -Wno-fatal"` in `env.sh` | workspace `0fb55ff` |
| 1.4 | `wsim rv32gc` (Verilator) | `forwarding_probe` 0/36 failed | `experiments/2026-11-27-verilator-real-path/` |
| 1.5 | `wsim starbug` (Verilator) | `forwarding_probe` 0/36 failed | same |
| 1.6 | `fp_vliw_probe` | 0/38 failed on Spike, starbug and rv32gc | same |
| 1.7 | Hand-scheduled dp/fir/fft | output checksums match; warm 1.47×/1.37×/1.25× | `experiments/2026-11-27-handsched-bench/` |
| 1.8 | Compare `config.vh` | D: copy = cvw `0d0b1da22`; `lm/fp` changes only 6 FP settings (`F/D/Q/ZFH/ZFA/ZCF`) 0→1 | `plan.md` 1.8 |
| 1.9 | Is a NOP needed between bundles? | No. Back-to-back 6 cycles/iter, 7 with a NOP, 12 scalar | `experiments/2026-11-27-bundle-issue/` |
| 1.10 | Cross-check on server Questa | On Questa 2023.2, original (A), fixed (B) and Verilator results are **identical down to cycles** (21 runs, 87 debug D lines) | `experiments/2026-11-27-questa-crosscheck/` |

## 3. Hardware facts confirmed

Measured in phase 1; these are the ground rules for the compiler work in phases 2–4.

| Item | Finding | Evidence |
| --- | --- | --- |
| Parallel issue | A 4-wide bundle issues in one cycle; cross-bundle RAW is forwarded immediately on lanes 0–3 (including store data) | 1.9 `bundle_gap_probe` |
| NOP between bundles | Not needed; adding one costs a cycle | 1.9 |
| Hint cost | The hint (`c.li x0,N`) itself takes one cycle | 1.9 (12 instructions = 6 cycles) |
| Line crossing | If hint + members cross a 64 B I-cache line, the bundle is rejected and runs in order; no error | 1.9, 1.7 (rejected bundles = line-crossing bundles, no exceptions) |
| 16-bit members | Compressed members are expanded to 32 bits before Decode | 1.9 |
| Branch prediction | The starbug config has `BPRED_SUPPORTED = 0` (rv32gc: 1); the same scalar loop takes 12 vs 10 cycles | 1.9, 1.8 |
| `minstret` | On starbug it does not count retirements on worker lanes 1–3; not an instruction count | 1.7 (dp VLIW: 270 instructions on Spike, `minstret` 184) |
| FP width | `Q_SUPPORTED = 1` gives `FLEN = 128` even on RV32 | 1.8 |

## 4. Lessons about measurement

- **A passing probe ≠ working bundles.** Probes compare against in-order results, so they pass even when bundles are rejected. Check bundles with the `+STARBUG_VLIW_DEBUG` output or with cycles (`experiments/2026-11-27-bundle-issue/tools/bundle_trace.py`).
- **Measure the scalar baseline on the same starbug core.** rv32gc has a different branch-prediction setting.
- **Separate cold and warm.** Kernels called once (dp, fft) include I-cache misses: dp is 1.15× cold, 1.47× warm.
- **The team's figures lack documented conditions.** 1.51/1.38/1.22 appear in the Writeup 594 PDF with no method; the LaTeX draft in the same repository still labels the same figure "placeholders". Use the tables here as the reproduced values. Details: [`phase1-verilator-report.md`](phase1-verilator-report.md) section 3.

## 5. What is left, and limits

| Item | Status | Next |
| --- | --- | --- |
| ~~1.10 cross-check on server Questa~~ | **Done** (2026-11-28): the fix does not change behavior; Verilator = Questa | |
| FP kernels on RTL | Probe only; the 5 CMSIS-DSP kernels not yet | 2.4–2.6 |
| PC seen by AUIPC/JAL/branches inside bundles; lane 1–3 div/rem stalls | Not checked | 3.4 |
| 0.3 rvr-starbug | Deferred (optional) | when needed |

## 6. What was built

| Kind | Location |
| --- | --- |
| Local cvw branch | `hw/cvw` `starbug-verilator` (`db201dcc6`), backup `patches/cvw/0001-Fix-Verilator-build-of-the-Starbug-core.patch` |
| Environment | `scripts/env.sh` (with `NONPROF`) |
| Bundle observation tool | `experiments/2026-11-27-bundle-issue/tools/bundle_trace.py` (per case, `--global`, `--func`) |
| Bundle gap probe | `experiments/2026-11-27-bundle-issue/bundle_gap_probe/` |
| Benchmark build and measurement | `experiments/2026-11-27-handsched-bench/tools/` (`build.sh`, `kernel_wrap.c`, `hint_dyn.py`) |

## 7. Implications for phase 2 onward

- **Benchmark runner (2.5)**: the Verilator model is ELF-independent. Build once per config and reuse it via `+ElfFile`, saving 40 s and 240 MB per ELF. Reuse the 1.7 `--wrap` wrapper and checksum approach.
- **Speedup measurement (2.6)**: measure the scalar baseline on the starbug core, in a warm state.
- **Analysis (3.3) and improvements (phase 4)**: some bundles are rejected for line crossing (7–25% of executed hints). The cycle cost was not measured, and the midterm report says removing most of them gained FIR only 0.34%. Measuring rejection share and actual cycle cost together could be a phase 3 question. Since a hint costs a cycle, bundles with few members gain little.
