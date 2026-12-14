# Phase 3 summary: analysis

English | [한국어](phase3-summary.ko.md)

Written: 2026-11-28 · Status: **complete**. Per-task details in the phase 3 table of [`plan.md`](plan.md); experiment records in `experiments/2026-11-28-{claims-audit,hw-constraints,kernel-bottlenecks,validation-gaps}/`. Earlier phases: [`phase1-summary.md`](phase1-summary.md), [`phase2-summary.md`](phase2-summary.md).

## 1. Bottom line

- **The reproduction holds.** Every numeric claim of the team was checked ([`phase3-1-differences.md`](phase3-1-differences.md)). All cycle tables, the issue-slot, ablation, code-size and integer-kernel static tables reproduce exactly; where documents and measurements disagree, the cause is known (predict option, alloc-vs-text ratio, whole-ELF-vs-function counts, a pre-layout-pass table). Two team tables stay unexplained (02 §2.1 `-mno-relax` layout-off column, 03 §4.4 predict-on row), and one claim cannot be reproduced at all ("unroll knee of 8": the knob changes no binary).
- **The compiler** is a greedy, block-local packetizer after register allocation with no timing model, plus a layout pass that only re-places hints (3.2).
- **The hardware** gives every bundle lane the hint's address as PC, so `auipc`, jumps and taken branches are wrong in **any** lane, not only lanes 1–3 as the contract says; the compiler never bundles them, the hand-scheduled CMSIS code does and passes by luck of layout (3.4).
- **Where LLVM loses to hand scheduling**: lms (0.854) loses 97% of its gap in one loop, through load/FMA/store stalls caused by register reuse, no load-above-store motion and no latency model, not through the dependence chain the team names (3.3).
- **What bundling itself is worth**: against a clang scalar baseline on the same core the CMSIS speedup is 1.72× (5) / 1.58× (10), of which ~1.31× is the bundling mechanism; the 13 integer kernels give 1.58× / 1.47× and run correctly on RTL for the first time (3.5).

## 2. Results by task

| # | Task | Result | Record |
| --- | --- | --- | --- |
| 3.1 | Reproduced vs reported numbers | Claim-by-claim table; ablation 24/24 (layout off), code size 30/30 (but "1.057×" is the alloc ratio; text 1.147×), "fir straddles 16 → 5" mixes whole-ELF and one-function counts (same function 7 → 5), unroll knobs change no CMSIS binary | `phase3-1-differences.md`, `experiments/2026-11-28-claims-audit/` |
| 3.2 | Compiler structure | Packetizer: post-RA, greedy, 64-instruction look-ahead, fixed heuristic scores, `NoSchedModel`; one memory op per bundle, loads never above stores, branches/calls/`AUIPC` are barriers. Layout pass: last pass, hints only; size model ignores the `c.beqz` range, cannot see linker relaxation, and the "`-mno-relax` diagnosed" comment is not implemented. Unroll knobs reach only constant-trip loops. Checker self-test 7/7 | `phase3-2-compiler-structure.md` |
| 3.4 | Hardware constraints | All lanes see the hint's address as PC: lane-0 `auipc` −2 B; taken branch/`jal` lands 2 B early, the rest of the bundle still executes, `jal` links its own address; lanes 1–3 branches do not redirect but `jal` writes `ra`. Dividers correct in every lane; a divide stalls the whole core equally; two divides in one bundle overlap (42 → 22 cycles) | `experiments/2026-11-28-hw-constraints/` |
| 3.3 | Per-kernel bottlenecks | Hot loops timed byte-for-byte on RTL; model with measured rules within 1 cycle on 5/6 loops. lms update loop 41 (hand) vs 53 (LLVM) = 97% of the gap; fir both ~30 cycles/8 taps (single-accumulator FMA chain + one declined bundle); LLVM fir straddle from the branch-size model, not relaxation | `experiments/2026-11-28-kernel-bottlenecks/` |
| 3.5 | Validation gaps | Integer-kernel `results.json` = layout-off build (13/13 all fields); RTL 52/52 correct, 1.579× vs clang scalar, 1.468× compat; unroll sweep identical code for factors 1–32; CMSIS vs clang scalar 1.719× (5) / 1.584× (10), compat 1.309 / 1.300; dct4_512 fails SNR with plain clang too | `experiments/2026-11-28-validation-gaps/` |

Lockstep verification against Spike was dropped (user decision: the goal is reproduction).

## 3. Measured timing of the `starbug` core

Used by the 3.3 model; each rule from a probe on RTL.

| Event | Cost |
| --- | --- |
| Accepted bundle (hint + up to 4 members) | 1 cycle; **the hint is free** |
| Declined bundle (crosses a 64 B line) | hint = 1-cycle NOP, members scalar |
| Load → use, FP result → use, FP result → store data | 2 cycles |
| Load issued right after a store | +1 cycle |
| Taken branch (no branch prediction in this config) | +2 cycles |
| Integer divide | stalls the whole core, any lane; two in one bundle overlap |

## 4. Corrections to earlier phases

| Earlier statement | Correction | Where marked |
| --- | --- | --- |
| 1.9: "the hint itself costs a cycle" | Wrong: the 6 cycles include the 2-cycle taken-branch penalty; an accepted hint costs nothing | 1.9 README, phase 1 report, `plan.md`, handoff |
| Phase 1 C3/C5: PC-reading and control-flow instructions are "lane-0 only" (contract) | They are unsafe in lane 0 too (3.4) | 3.4 record, `plan.md` |

## 5. Lessons about measurement

- **Run everything after `source scripts/env.sh`, and distrust results that agree too well.** Without it a Xilinx Vitis objcopy came first on `PATH` and wrote nothing, so every byte hash was equal for a wrong reason (3.1).
- **Compare counts in the same unit.** Spike counts 3 kernel runs, the RTL `CCNT` one (3.3); the team's "16 → 5" mixed a whole ELF with one function, and "1.057×" was allocated bytes, not code (3.1).
- **Find which compiler state a team table came from.** The ablation table and the integer `results.json` both predate the layout pass and match only with it off (3.1, 3.5).
- **Separate known penalties before naming a cost.** 1.9 read a 2-cycle taken-branch penalty as the hint's cost; probes with and without the branch settled it (3.3, 3.4).
- **A loop timed out of context must keep its bytes and its offset in the 64 B line**, or its bundles and straddles are not the original's (3.3).
- **Small tool traps**: the team runner needs `--backend-flags=-x` (a bare `-x` is parsed as an option); the checker self-test writes into the team repo, so run it on a copy; RTL console output is interleaved with `STARBUGDBG` lines, so filter them before comparing.

## 6. Phase 4 candidates, ranked by evidence

| # | Candidate | Evidence | Expected effect | Risk / cost |
| --- | --- | --- | --- | --- |
| 1 | Latency-aware scheduling before register allocation (a scheduling model for `starbug-vliw`), so taps are interleaved and not serialised through one register | 3.3: lms update loop stalls 22 vs 10; 12 cycles/iter | up to ~49k cycles on lms_n128 (0.854 → ~1.0 of hand); likely helps other store-heavy loops | moderate: LLVM scheduling model + checking that the packetizer still finds the same bundles *(Phase 4: tried with four borrowed models, no gain; the blocker is aliasing before register allocation, see `experiments/2026-11-28-latency-sched/`.)* |
| 2 | Alias information in the packetizer (let loads move above stores to provably different objects) | 3.2, 3.3 | part of #1's gain; independent of #1 | correctness must be proven (the checker cannot see memory) *(Phase 4: in the packetizer it is too late (−0.1%); needed before register allocation.)* *(Done in phase 4 via LLVM's runtime alias check: lms −25%, geomean 1.416 → 1.540; `experiments/2026-11-28-alias-versioning/`.)* |
| 3 | Fixed-point branch-size model in the layout pass (team's own proposal) | 3.3: the fir hot-loop straddle comes from a mis-sized `c.beqz` | ~2 cycles/iter on fir (≈ 8k cycles on fir_n128); removes the predict-option trade-off | small, contained in one pass |
| 4 | Checker rule: flag `auipc`/jumps/branches in **any** lane; fix the contract text | 3.4 | correctness tooling; would flag the hand-scheduled fir/dct4/biquad bundles | small |
| 5 | Why the unroll knobs change nothing | 3.1 (c), 3.5 | unknown; needed before any unroll study | investigation *(Phase 4: the factor knobs were dead code (count reset by the unroller); made to work, the integer knee is 4, not 8; `experiments/2026-11-28-unroll-knobs/`.)* |
| 6 | Several accumulators under `-ffast-math` (fir, lms filter loop) | 3.3: both builds bound by one FMA chain | beyond hand-scheduled; changes FP rounding (SNR must still pass) | moderate *(Phase 4: two accumulators came with candidate 2; four add +1.1%; the real limit was packetizer look-ahead stalls: with look-ahead 4, CMSIS 1.657; `experiments/2026-11-29-multi-accumulator/`.)* |

Team items not supported by our data as the first target: modulo scheduling (would fix #1 too, but larger); linker-relaxation handling (no measured cost in the cases analysed).

## 7. Open items and limits

- The LLVM unit test `starbug-vliw-packetizer.ll` was not run: it needs `FileCheck`, which is not in our LLVM build; building it was refused by the session's permission check. *(Resolved in phase 4: built and PASS, 2026-11-28.)*
- The hand-scheduled lms update loop is 3 cycles slower on RTL than the model (41 vs 38).
- The cause of the identical unroll binaries in the integer kernels was not investigated.
- dct4_512 SNR failure: confirmed as a clang code-generation issue, not investigated further (decision 2026-11-28).
- biquad block-boundary analysis (in the original 3.3 text) not done: biquad is within 2% of hand.

## 8. What was built

| Kind | Location |
| --- | --- |
| Claim checks | `experiments/2026-11-28-claims-audit/tools/` (`count_bundled.py`, `code_size.py`, `build_ablation.sh`, `build_unroll.sh`) |
| Hardware probes | `experiments/2026-11-28-hw-constraints/{pc_probe,div_probe}/`, `tools/scan_lane0_pc.py` |
| Loop analysis | `experiments/2026-11-28-kernel-bottlenecks/tools/` (`hot_listing.py`, `extract_loop.py`, `loop_model.py`), `loop_bench/` |
| Validation | `experiments/2026-11-28-validation-gaps/tools/` (`compare_static.py`, `int_table.py`, `build_unroll_int.py`, `build_clang_scalar.sh`, `cmsis_table.py`) |
| Config | `hw/cvw/config/deriv/starbug_scalar/` (generated, git-ignored) |
