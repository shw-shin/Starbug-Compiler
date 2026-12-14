# 2026-11-27: Do bundles really issue in parallel, and is a NOP needed between bundles? (plan 1.9)

English | [한국어](README.ko.md)

Questions:
1. Are the `forwarding_probe` bundles actually accepted as bundles by the RTL? (Passing the probe cannot tell: in-order execution gives the same answers.)
2. Is a scalar NOP needed between two consecutive bundles?

## Conditions

| Item | Value |
| --- | --- |
| cvw | `hw/cvw` `starbug-verilator` `db201dcc6`, `source scripts/env.sh` |
| Tools | GCC 14.2.0, Spike 1.1.1-dev, Verilator 5.036 |
| Observing bundles | Debug output already in the RTL: `wsim ... --args "+STARBUG_VLIW_DEBUG"` (`wallypipelinedcore.sv:231-260`). Prints `STARBUGDBG D valid=… i0..i3=…` while a bundle is in Decode |
| Analysis script | `tools/bundle_trace.py`: matches each hint in the objdump (`c.li zero,N`) and its N following instructions against the D lines. 16-bit members are expanded to 32 bits as the RTL does (includes an RVC expander) |
| New probe | `bundle_gap_probe/` (workspace cvw untouched). ELF sha256 `e192874d9cf4069a…` |

## Result 1: are `forwarding_probe` bundles accepted?

`wsim starbug --elf forwarding_probe.elf --sim verilator --args "+STARBUG_VLIW_DEBUG"` (0/36 failed; the 145 MB output is kept out of git in `build/experiments/2026-11-27-bundle-issue/`; D lines only in `logs/01_starbug_forwarding_debug.D_lines.txt`).

| | Count |
| --- | --- |
| Static hints in the case functions | 39 |
| Seen as bundles in Decode | **27** |
| Not seen (ran in order) | **12** |
| Of those, crossing a 64 B I-cache line | **12 (all)** |

- All 12 rejected bundles (2 B hint + members) cross a 64 B line (the `bundle_ok` condition in `ifu.sv:395-510`, documented in `HARDWARE_CONTRACT.md` section 5). Every bundle that fits in its line was accepted. Per-case table: `logs/01_bundle_trace.txt`; per-bundle counts independent of case boundaries: `logs/01_bundle_trace_global.txt`.
- Rejected: `pre_slot0_rs1_gap_before_hint`, `slot1_to_scalar_rs1_gap_after_bundle`, `lane2_to_scalar_rs2_regreg_no_gap`, `post_bundle_two_stores_no_gap`, `dual_lane_dual_source_gap_after_bundle`, `triple_store_path_no_gap`, all 4 `snippet_shape_*` (loop16 on all 16 iterations), the second bundle of `two_bundle_dual_consumer_hint`, and `two_bundle_dual_consumer_scalarized`.
- So in our build about a third of the probe's bundles are not actually exercised, and the probe still passes. Address layout depends on compiler, crt, and linker, so the team's build may have differed.
- The first matching attempt showed many bundles as "not seen". Cause: the RTL expands 16-bit members to 32 bits before Decode (`4f05` → `00100f13`). Fixed by adding an RVC expander to the script.
- Console characters appear a few cycles after the pipeline events, so for adjacent cases with identical bundles (no_gap/gap pairs) case attribution can shift by one. Hence the per-bundle check (`--global`): bundles whose hints all cross a line were seen 0 times in Decode, and every bundle with a hint that fits was seen at least once.

## Result 2: is a NOP needed between bundles? (`bundle_gap_probe`)

Bundle A (`t0+=a2, t1+=a3, t2^=a4, t3+=a5`) and bundle B (`a2+=t1, a3+=t2, a4+=t3, a5+=t0`): every lane of B reads a lane result of the immediately preceding A (cross-bundle RAW on lanes 0–3). The loop body is 64 B aligned and shorter than 64 B, so nothing crosses a line. Results are checked against an in-order C model; cycles per iteration = (mcycle(72 iters) − mcycle(8 iters)) / 64.

| Variant | Spike (instrs/iter) | rv32gc RTL cycles/iter | starbug RTL cycles/iter | Result (all 3) |
| --- | --- | --- | --- | --- |
| `back_to_back` (no separator) | 12 | 12.18 | **6.00** | PASS |
| `nop_between` (4 B `nop`) | 13 | 13.18 | 7.00 | PASS |
| `cnop_between` (2 B `c.nop`) | 13 | 13.18 | 7.00 | PASS |
| `scalar` (no hints) | 10 | 10.15 | 12.00 | PASS |
| `back_to_back_store` (B lane 0 does `sw` of A's lane-3 result) | 12 | 12.18 | **6.00** | PASS |
| `scalar_store` | 10 | 10.03 | 12.00 | PASS |

Logs: `logs/02_spike_bundle_gap.log`, `logs/03_wsim_rv32gc_bundle_gap.log`, `logs/04_wsim_starbug_bundle_gap.log`.

## Conclusions

1. **No NOP is needed between consecutive bundles.** With bundles placed back to back, cross-bundle RAW on every lane (including store data) is forwarded correctly. A NOP costs one cycle per iteration.
2. **Bundles really issue in parallel.** 12 instructions (including 2 hints) take 6 cycles: hint A, bundle A, hint B, bundle B, `addi`, `bnez`, one cycle each. **The hint itself costs a cycle** (matches the LLVM `StarbugVLIWBundleLayout.cpp` note "the core still fetches and retires the two-byte hint as a NOP"). **Correction (2026-11-28, plan 3.3)**: wrong. The 6 cycles are bundle A, bundle B, `addi`, `bnez` plus the 2-cycle taken-branch penalty (the scalar loop is 10 instructions + 2 = 12); an *accepted* bundle's hint costs no cycle, because the fetch unit takes the hint and its members in one fetch. Only a *declined* hint runs as a 1-cycle NOP. Evidence: `experiments/2026-11-28-kernel-bottlenecks/`.
3. **Bundles crossing a 64 B line silently run in order.** Correctness probes do not catch this, so bundle performance must be checked with D-stage observation or cycle counts.
4. **The starbug config has branch prediction off** (`config/starbug/config.vh`: `BPRED_SUPPORTED = 0`; rv32gc has 1). That is why the same scalar loop takes 12 cycles on starbug and 10 on rv32gc. Scalar baselines for speedup must be measured on the same starbug core. Other config differences: `Q_SUPPORTED = 1`, `ZCD_SUPPORTED = 0`.

## Reproduce

```bash
source scripts/env.sh
cd experiments/2026-11-27-bundle-issue/bundle_gap_probe && make && cd -
make -C hw/cvw/examples/C/forwarding_probe
G=$PWD/experiments/2026-11-27-bundle-issue/bundle_gap_probe/bundle_gap_probe.elf
spike --isa=rv32gc $G                                     # logs/02_spike_bundle_gap.log
cd hw/cvw
wsim rv32gc  --elf $G --sim verilator                     # logs/03_wsim_rv32gc_bundle_gap.log
wsim starbug --elf $G --sim verilator                     # logs/04_wsim_starbug_bundle_gap.log
wsim starbug --elf examples/C/forwarding_probe/forwarding_probe.elf --sim verilator --args "+STARBUG_VLIW_DEBUG" > /tmp/dbg.log
riscv64-unknown-elf-objdump -d examples/C/forwarding_probe/forwarding_probe.elf > /tmp/fp.dis
python3 ../../experiments/2026-11-27-bundle-issue/tools/bundle_trace.py /tmp/dbg.log /tmp/fp.dis            # logs/01_bundle_trace.txt
python3 ../../experiments/2026-11-27-bundle-issue/tools/bundle_trace.py /tmp/dbg.log /tmp/fp.dis --global   # logs/01_bundle_trace_global.txt
```

The analysis script takes about a minute on the full log (~1M lines).
