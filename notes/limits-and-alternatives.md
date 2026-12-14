# Starbug: limits and alternatives

English | [한국어](limits-and-alternatives.ko.md)

Written: 2026-12-07. **No further improvement work is planned** (user decision, 2026-12-07). This document collects what still limits the result after phase 4 and the upper-bound analysis (plan 5.1), and for each limit an alternative, with an estimate of its effect where one can be computed. It is meant for the report and for anyone who continues the work.

Sources: [`phase4-summary.md`](phase4-summary.md) (§9 limits, §11 open items), [`../experiments/2026-12-07-upper-bound/`](../experiments/2026-12-07-upper-bound/README.md) (bounds, cycle breakdown), earlier phase summaries.

## 1. Where the result stands

| | team-method geomean (5) | (10) |
| --- | ---: | ---: |
| LLVM baseline (phase 2) | 1.402 | 1.366 |
| hand-scheduled (team) | 1.465 | 1.404 |
| **final build (phase 4)** | **1.596** | **1.585** |
| bound (a): the final build's instructions, ideally scheduled | 2.460 | 2.304 |
| bound (b): only the essential work, one memory port | 3.189 | 3.080 |

The final build gets 41% (a) / 27% (b) of the reachable gain. Mean share of its cycles (5): essential memory operations + D$ misses 51.6%, code overhead 13.9%, scheduling loss 31.0%, not modelled 3.4%.

## 2. How the estimates were made

All estimates in this document reuse the window traces and the issue model of plan 5.1 (`experiments/2026-12-07-upper-bound/tools/estimates.py`, output `logs/estimates.md`). **No new build and no new RTL run**: they are model estimates, not measurements.

- "Final build with X" = measured RTL cycles − (model cycles − model cycles with X). The unmodelled rest (≤ 7%) is kept unchanged.
- "Bound with X" = the bound recomputed with the changed hardware rule; it says what an ideal compiler could reach, not what the current compiler would reach.
- The model never overestimated the RTL on 40/40 runs (−7.1 … 0.0%), so the rules are trustworthy; the "what if" rules (no branch penalty, two memory ports) are assumptions about hardware that does not exist.

## 3. Summary

| # | Limit | Size now | Alternative | Estimated effect (geomean, 5) | Cost |
| --- | --- | --- | --- | --- | --- |
| A1 | No overlap across loop iterations (scheduling loss) | 31% of cycles; FFT 31–42% | Modulo scheduling, or a latency-aware packetizer after alias information | up to 1.596 → **2.460** (bound (a)) | Large (compiler) |
| A2 | In-place calls fail the runtime overlap check | dct4 only | Accept source = destination for element-wise loops | dct4_512 −14%, dct4_2048 −13% (optimistic); 1.596 → 1.646 | Small (compiler) |
| A3 | biquad runs its stages one after another | dependence term 1,584 of 3,038 cycles | Interleave the stages (loop fusion with skew) | up to ~1,060 cycles less on biquad_n128 (chain 527) | Medium (compiler) |
| A4 | Code size +44% (CMSIS kernels) | +18 KB | Interleave only where the cost model says it pays | not estimated | Small–medium |
| A5 | Line-crossing bundles after linker relaxation | 41 left | Lay out after linking, or `-mno-relax` | 1.596 → 1.610 (all declines removed) | Medium |
| B1 | One memory operation per bundle | sets every bound (b) | Second load/store port, or register blocking (algorithm change) | bound (b) 3.189 → **5.223**; bound (a) 2.460 → 3.395 | Large (hardware + compiler) |
| B2 | Branch prediction off in `starbug` (taken branch +2) | | Enable the predictor in the `starbug` configuration | final 1.596 → 1.650 (perfect prediction); bound (a) → 2.586 | Small (configuration) |
| B3 | D$ misses | dct4_2048 23%, rfft2048 16% of cycles | Larger D$, prefetching, blocking for cache | final 1.596 → 1.697 (no misses); bound (b) → 3.741 | Medium (hardware) |
| B4 | Every lane sees the hint address as PC; no check inside a bundle | 36 unsafe bundles in hand code | Per-lane PC in hardware, or keep the rule in the checker (done) | correctness, not speed | Medium (hardware) |
| B5 | Traps inside a bundle untested | | Test `mepc` behaviour with a faulting member | correctness | Small (test) |
| C1–C7 | Method limits (§6) | | | | |

## 4. Compiler limits

### A1. No overlap across loop iterations

- **Evidence**: model − bound (a) is 31% of the final build's cycles (5). Per function the model is 1.3–2.9× its bound; largest in `arm_cfft_f32` (2.87) and `stage_rfft_f32` (inlined in `arm_rfft_fast_f32`, 2.59). In `stage_rfft_f32` each element runs a 5-deep FP chain (10 cycles) after its loads, and the next element's loads wait behind the stores.
- **Why**: the packetizer works inside one basic block, after register allocation, with no latency model; the existing pipeliner is switched off in the team Makefile (`-starbug-vliw-enable-machine-pipeliner=false`); loads do not move above stores without alias information.
- **Alternative**: software pipelining (modulo scheduling) for the hot loops, or a packetizer that knows latencies and works on loops whose aliasing is resolved (candidate 2's checked copies already give no-alias information). Phase 4 showed that a global look-ahead knob gets part of this (+3.6%); a per-loop method is the proper form.
- **Estimate**: reaching bound (a) everywhere = 1.596 → 2.460 (5) / 1.585 → 2.304 (10). This is a ceiling; register pressure and code size will keep a real implementation below it.

### A2. In-place calls take the serial copy

- **Evidence**: `arm_dct4_f32` calls `arm_scale_f32`, `arm_mult_f32` and `arm_cmplx_mult_cmplx_f32` with source = destination. The runtime check of candidate 2 sees overlap and runs the non-interleaved copy (41 of `arm_scale_f32`'s 44 bundles never execute); `arm_scale_f32` takes 3,283 model cycles against a bound of 1,230.
- **Alternative**: for loops where each iteration reads and writes the same index, equality of the pointers is safe; extend the check to `dst == src || no overlap` (LLVM's difference checks can express this).
- **Estimate** (optimistic: the three functions reach their own bound (a)): dct4_512 52,011 → 44,636 (−14%), dct4_2048 221,788 → 192,845 (−13%); geomean 1.596 → 1.646 (5).

### A3. biquad stage order

- **Evidence**: bound (a) of biquad_n128 is set by the dependence chain: 3 stages × 128 samples × 4 cycles (`acc1` → `d1` → next `acc1`) = 1,584 of its 1,836 cycles. With the stages interleaved the chain is 527.
- **Alternative**: process sample n of stage k+1 right after sample n of stage k (fuse the stage loop with a skew). The C source allows it; no build does it, and the hand-scheduled code does not either.
- **Estimate**: up to ~1,060 cycles (35%) less on biquad_n128; bound (b) 1,087. Small effect on the geomean of 10, larger on the headline set (biquad_n128 is one of 5).

### A4. Code size

- **Evidence**: CMSIS `arm_*` functions +44% (whole `.text` +12.5%), from the checked and unchecked loop copies (candidate 2).
- **Alternative**: let the cost model choose which loops to interleave (phase 4 forced N = 4 for every eligible loop); drop the unchecked copy where the check always fails or always passes.
- **Estimate**: not computed.

### A5. Line-crossing bundles

- **Evidence**: candidate 3 fixed the branch-size model; 41 crossings remain in dct4_2048 and rfft512 kernels, from linker relaxation of calls after the layout pass.
- **Alternative**: run the layout step after relaxation (a linker-side pass), or build with `-mno-relax` (costs code size).
- **Estimate**: removing every declined bundle: 1.596 → 1.610 (5), 1.585 → 1.593 (10). Small.

## 5. Hardware limits

### B1. One memory operation per bundle

- **Evidence**: every bound (b) is set by the number of memory operations; FP width and dependence chains never bind. With one port the best possible is ~3.2× (team method).
- **Alternatives**:
  - A second load/store lane (dual-ported or banked D$). The compiler would then have to pair memory operations (packetizer rule, checker, layout).
  - Fewer memory operations without new hardware: register blocking (compute several fir outputs per pass and reuse loaded values). This is an algorithm/library change, below bound (b) as defined.
- **Estimate**: bound (b) 3.189 → **5.223** (5); bound (a) of the current code 2.460 → 3.395. The final build as compiled today would gain nothing without compiler support.

### B2. Branch prediction is off in the `starbug` configuration

- **Evidence**: `BPRED_SUPPORTED = 0` (phase 1); every taken branch costs 2 extra cycles. The team-method numerator (GCC on `rv32gc`) runs with prediction on.
- **Alternative**: enable the cvw predictor in the `starbug` configuration (and check it with bundles).
- **Estimate** (perfect prediction, an upper estimate): final build 1.596 → 1.650 (5), 1.585 → 1.659 (10); bound (a) → 2.586. A real predictor gets less.

### B3. Data-cache misses

- **Evidence** (RTL counters over the measured window): dct4_2048 50.6k cycles (23%), rfft2048 13.8k (16%), dct4_512/rfft512 ~10%; fir/lms < 1%. The same in every build.
- **Alternatives**: a larger D$ (16 KiB 4-way now), a prefetcher, or cache blocking in the FFT.
- **Estimate** (no misses at all): final build 1.596 → 1.697 (5), 1.585 → 1.707 (10); bound (b) → 3.741.

### B4. PC semantics inside a bundle

- **Evidence** (3.4): all lanes see the hint address as PC; `auipc`, jumps and taken branches are wrong in every lane, lane 0 included. The hardware checks nothing inside a bundle. The checker now rejects these (candidate 4); 36 bundles in the team's hand-scheduled CMSIS code break the rule and pass by layout.
- **Alternatives**: give each lane its own PC in hardware (then lane-0 branches would be legal), or keep the restriction in the contract and the checker (current state).

### B5. Traps inside a bundle

- Untested: which `mepc` a faulting member reports, and whether the bundle restarts correctly. Alternative: a directed test (misaligned or page-faulting load in lane 0 of a bundle).

## 6. Limits of the method and the evidence

| # | Limit | Alternative |
| --- | --- | --- |
| C1 | Options (N = 4, look-ahead 4) were chosen on the evaluation benchmarks; the integer kernels are only a partial hold-out | Choose on one set, report on another (e.g. Embench-IoT or more CMSIS functions) |
| C2 | One configuration (`starbug`, prediction off, 64 B lines, 16 KiB caches) | Repeat the final runs on a second configuration (prediction on, B2) |
| C3 | The team-method numerator is GCC on another core (`rv32gc`) | Report same-core and clang-scalar ratios next to it (done in 4.4: same core 1.866 (5)) |
| C4 | The hand-scheduled reference breaks the any-lane PC rule | State it with every "faster than hand" claim; a corrected hand version would be a fairer reference |
| C5 | dct4_512 fails SNR in every clang build (114 < 118 dB) | Investigate clang's FP code generation for `arm_dct4_f32` (not done by decision) |
| C6 | Bounds assume unlimited renaming registers, perfect layout, unchanged miss cycles; bound (b) keeps the CMSIS algorithm; its M, F, R are minima over four builds | Read them as ceilings, not targets; the measured model agreement (−7.1 … 0%) supports the rules, not the ceilings' reachability |
| C7 | The team's Questa version is unknown; local runs are Verilator, cross-checked on Questa 2023.2 | Accepted (user decision, 2026-11-28) |

## 7. If someone continues

Order by effect per cost, from the estimates above:
1. **B2** branch prediction (configuration only; +3.4% even for today's code).
2. **A2** in-place overlap check (small compiler change; dct4 −13…−14%).
3. **A1** overlap across iterations (largest headroom, largest work).
4. **B1** second memory port (only with compiler support; raises the ceiling from ~3.2× to ~5.2×).
5. A3, B3, A5, A4 as needed.
