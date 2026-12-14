# 2026-12-07: How far is the final build from the limit? (upper-bound analysis)

English | [한국어](README.ko.md)

**Question.** The final phase-4 build reaches a team-method geomean of 1.596 (5 headline benchmarks). Is that close to what this hardware allows, or is there still room in the compiler?

**Answer.** There is a lot of room. On the 5 headline benchmarks the final build gets **41%** of the gain that is reachable with its own instructions (bound (a): 2.460), and **27%** of the gain reachable with only the essential work (bound (b): 3.189). The largest loss is scheduling: on average 31% of the final build's cycles are cycles that the same instructions, packed better, would not need. The hardware limit does bind the ideal: in every benchmark bound (b) is set by the single memory port (one load/store per bundle).

Scope (user decision 2026-12-07): all 10 CMSIS-DSP benchmarks, integer kernels excluded, both bounds. No compiler or RTL change. One extra Verilator build of the unmodified testbench with a testbench parameter switched on (below).

## Two bounds

| Bound | Fixed | Free | Shows |
| --- | --- | --- | --- |
| **(a) same code** | the build's dynamic instruction stream, its basic-block order, branch costs, cache misses | order inside each block, register renaming (true dependences only), bundling | what the packetizer/scheduler leaves |
| **(b) essential work** | data loads/stores, FP operations, dependence chains of the computation, D$ misses | all integer work (addresses, counters), control, stack accesses (spills, saves), I$ | what the whole compiler (incl. instruction selection and loop overhead) leaves |

Both are **lower bounds on cycles** (upper bounds on speed): every term is a condition any schedule must meet.

### Hardware rules used (all measured on the `starbug` RTL in 1.9 / 3.3 / 3.4)

- An accepted bundle issues in 1 cycle; its hint is free. At most one lane-0-only op (load, store, CSR, `auipc`) per bundle; up to 4 ops per bundle; FP and integer ops in any lane.
- Branches and jumps are never in a bundle (contract, candidate 4); a taken one costs 2 extra cycles (no branch prediction).
- Result latency: load 2, FP 2, integer multiply 2, integer ALU 1; a load right after a store waits 1 cycle.

### Bound (a), per build (`tools/ublib.py: bound_a`)

Walk the measured window's dynamic instruction stream (Spike `-l --log-commits`, the instructions between the two `csrr mcycle` in `start_trigger`/`stop_trigger`, the same region the benchmark's CCNT measures). Split it into dynamic blocks at each branch/jump. For a block that cannot start before cycle S:
- each instruction issues no earlier than S and its operands' ready times (true register dependences; a load also waits for the last store to the same address);
- the branch issues no earlier than S + max(lane-0 ops, ⌈ops / 4⌉), and after the last other instruction;
- the next block starts after the branch + 1 (+2 if taken).

Hints are dropped (a perfect layout has no declined bundles). The result + the build's own D$ and I$ miss cycles (RTL counters, below) = bound (a).

### Bound (b), per benchmark (`tools/ublib.py: essential`)

From each build's trace: M = data loads + stores (not `sp`-based), F = FP operations, R = the longest dependence chain when only data loads (2) and FP ops (2) cost time (integer ops and stack accesses pass values on with no delay; memory dependences by address). Take each as the **minimum over the four builds** (GCC scalar, hand, LLVM baseline, final): each value is achieved by some real program. Bound (b) = max(M, ⌈(M + F) / 4⌉, R) + the smallest D$ miss cycles.

**Hand check of M** against the CMSIS C source (`ARM_MATH_LOOPUNROLL` not defined, so the generic loops; T taps, N samples, K stages):

| Function | Formula | Formula | Trace (all 4 builds) |
| --- | --- | ---: | ---: |
| `arm_fir_f32` (T=256, N=128) | N(2T+3) + 2(T−1) | 66,430 | 66,434 |
| `arm_lms_f32` (T=256, N=128) | N(5T+5) + 2(T−1) | 164,990 | 164,995 |
| `arm_biquad_cascade_df2T_f32` (K=3, N=128) | K(9 + 2N) | 795 | 799 |
| `arm_bitreversal_32` (table length 440 / 1,800) | 3·len loads, 2·len stores | 1,320 + 880 / 5,400 + 3,600 | same |
| `arm_cmplx_mult_cmplx_f32`, `arm_mult_f32`, `arm_scale_f32` (N) | 4N+2N, 2N+N, N+N | | same |
| `stage_rfft_f32` (L complex) | 6L loads, 2L stores | 1,536 + 512 (L=256) | 1,534–1,536 + 512 |
| `arm_dct4_f32` own loops (N) | 5N loads, 5N+1 stores | 2,560 + 2,561 (N=512) | 2,569 + 2,561 (LLVM); GCC +N |

The extra 4–5 accesses are the instance-structure fields and the trigger store. GCC loads `S->normalize` again in every iteration of the last `arm_dct4_f32` loop (+N); the LLVM builds hoist it, so the minimum is the LLVM count. The radix-8 butterfly and `arm_cfft_f32` counts were not derived by hand; all four builds agree within 0.1%.

What (b) does **not** allow: fewer data accesses than the C source makes, e.g. reusing loaded values across outer-loop iterations (register blocking several fir outputs). That would be an algorithm change, and it is the only way below (b).

### Checking the issue model, and the cache misses

The same rules as an in-order model of the code as emitted (`ublib.model`: its bundles, declined line-crossing bundles as NOP + scalar) stayed up to 26% below RTL for dct4 and rfft (13% for GCC rfft512). To see why, the unmodified cvw testbench was Verilated once with its parameter `PrintHPMCounters=1` (`wkdir/starbug_hpm`, not in git). With `+TEST=embench` its `loggers.sv` prints the hardware counters over exactly start_trigger → stop_trigger (CCNT matches the earlier runs 40/40). `tools/hpm_run.py` stops each run after the first CCNT (the embench flow would rerun the ELF once per embench test; it tried to write `.sim.output` files into a path that does not exist, so nothing was written).

**Model + D$ and I$ miss cycles is within −7.1% … 0.0% of RTL for all 40 runs, never above** (table 7). So no rule is more expensive than the hardware, and the bounds built on these rules are valid. The rest (up to 7%, mostly fir/lms final) is not modelled. D$ misses are the same in all builds (`dct4_2048` 50.6k cycles = 23% of its final cycles; `rfft2048` 13.8k): a data-size effect, counted inside both bounds.

Adding memory dependences by address to bound (a) changed nothing in 40/40 runs.

## Results (`logs/tables.md`)

Team-method speedups (GCC scalar on `rv32gc` / cycles), geomeans:

| Set | baseline | hand | **final** | bound (a) of final | bound (b) | share of reachable gain, (a) / (b) |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| 5 headline | 1.402 | 1.465 | **1.596** | 2.460 | 3.189 | **41% / 27%** |
| all 10 | 1.366 | 1.404 | **1.585** | 2.304 | 3.080 | 45% / 28% |

Share of the reachable gain = (final − 1) / (bound − 1). In cycles, the final build is 1.17× (biquad_n1) to 1.83× (rfft512) above bound (a) and 1.40× to 3.57× above bound (b) (table 1).

![Where the final build's cycles go](figures/cycle_breakdown.png)

Where the final build's cycles go (mean share per benchmark; table 4):

| Part | 5 headline | all 10 |
| --- | ---: | ---: |
| bound (b): essential memory ops + D$ misses | 51.6% | 53.5% |
| code overhead (integer work, control, spills, extra FP, I$ misses) = (a) − (b) | 13.9% | 16.0% |
| **schedule**: the same instructions, packed better = model − (a) | **31.0%** | 26.6% |
| not modelled (RTL − model − misses) | 3.4% | 3.9% |

## Findings

1. **The final build is not near the hardware limit.** Packing its own instructions better would make it 1.54× faster on the headline geomean (2.460 / 1.596); removing all non-essential work, 2.0× (3.189 / 1.596).
2. **Scheduling is the largest loss, largest in the FFT code** (dct4, rfft: 31–42% of cycles). Example: the `stage_rfft_f32` loop (inlined into `arm_rfft_fast_f32`) loads, then runs a 5-deep FP chain (sub → mul → add → add → mul, 2 cycles each), then stores; the next element's loads come only after those stores (they may not move above them unless `p` and `pOut` are known apart; not checked further), so the chain latency is never hidden. Per function, model / bound (a) is 1.3–2.9 (largest `arm_cfft_f32` 2.87, `arm_scale_f32` 2.67).
3. **In-place calls take the slow path.** `arm_dct4_f32` calls `arm_scale_f32`, `arm_mult_f32` and `arm_cmplx_mult_cmplx_f32` with source = destination. The runtime overlap check of candidate 2 sees overlap and runs the non-interleaved copy, which serialises every element through one register (`flw fa4` → `fmul fa4` → `fsw fa4`); the interleaved copy never runs (41 of `arm_scale_f32`'s 44 bundles are never executed). `arm_scale_f32` takes 3,283 model cycles against a bound of 1,230. Element-wise in-place is safe; the check rejects it.
4. **biquad is limited by its own loop order.** Bound (a) is set by the dependence chain (1,584 of 1,836): each stage carries a 4-cycle recurrence per sample (`acc1` → `d1` → next `acc1`), and the code runs the 3 stages one after another. Bound (b) (799) assumes the stages are interleaved (sample n of stage 2 right after sample n of stage 1), which the C source allows but no build does.
5. **For the ideal compiler, the single memory port is the limit.** In every benchmark (b) is set by M, not by FP width or chains. Beyond ~3.1–3.2× (team method), only fewer memory operations (register blocking, an algorithm change) or a second memory port would help.
6. Hand-scheduled code has a lower bound (a) speedup than the final build on all 10 benchmarks (table 3: e.g. fir_n128 2.77 vs 3.12): the final build's code is also better raw material, not only better scheduled.

## Limits

- Bound (a) assumes unlimited registers for renaming and a perfect layout (no declined bundles). It is not shown to be reachable; it is a floor.
- Bound (b) keeps the C source's data accesses and the CMSIS algorithm; a different algorithm could go lower. Its M, F and R are minima over four builds, each reached by some build, but not necessarily all by one.
- Miss cycles are taken from the RTL and assumed unchanged by a better schedule (same accesses; the in-order core stalls the whole pipe on a miss).
- Divide cycles: 0 in every window (RTL counter), so the divider is not a factor.
- One configuration (`starbug`, branch prediction off, 64 B lines, 16 KiB 4-way caches).

## Next steps this suggests (not done)

- Overlap across loop iterations for the FFT and streaming loops: modulo scheduling or a latency-aware packetizer after alias information (candidates 1/6 in their proper form).
- Make the runtime overlap check accept source = destination for element-wise loops (finding 3).
- Interleave the biquad stages (finding 4).

## Files

- `tools/ublib.py`: window trace, issue model, bound (a), essential work for (b)
- `tools/run_a.py` → `data/bound_a.tsv`, `logs/bound_a_functions.tsv`; `tools/run_b.py` → `data/bound_b.tsv`; `tools/hpm_run.py` → `data/hpm.tsv`
- `tools/estimates.py` → `data/estimates.tsv`, `logs/estimates.md`: what-if estimates (perfect branch prediction, two memory ports, no D$ misses, no declined bundles, in-place fix) for [`notes/limits-and-alternatives.md`](../../notes/limits-and-alternatives.md); model estimates, not measurements
- `tools/tables.py` → `logs/tables.md` (asserts every bound ≤ model ≤ RTL); `tools/figure.py` → `figures/cycle_breakdown.png`
- Traces (gzip, ~5 MB): `build/experiments/2026-12-07-upper-bound/traces/` (not in git)

## Reproduce

```bash
source scripts/env.sh
make -C $WALLY/sim/verilator WALLYCONF=starbug TEST=hpm PARAM_ARGS=PrintHPMCounters=1 \
     $WALLY/sim/verilator/wkdir/starbug_hpm/Vtestbench          # ~1.5 min
E=experiments/2026-12-07-upper-bound
python3 $E/tools/run_a.py && python3 $E/tools/run_b.py && python3 $E/tools/hpm_run.py   # ~5 min
python3 $E/tools/tables.py > $E/logs/tables.md && python3 $E/tools/figure.py > /dev/null
```

The ELFs are those of 2.4 (GCC scalar, hand), 2.9 (baseline) and 4.3 (final) under `build/experiments/`; RTL cycle counts come from `experiments/2026-11-29-phase4-perf/data/cmsis_cycles.tsv`.
