# 2026-11-28: PC and control flow inside bundles, dividers in worker lanes (plan 3.4)

English | [한국어](README.ko.md)

Questions (the two items left open in 3.4 after 1.9):
1. What PC do `auipc`, `jal` and branches see inside a bundle, and what happens to the other members when a branch in a bundle is taken?
2. Do `div`/`rem` (and `mul`, `fdiv.s`) in worker lanes give correct results, and do they stall the other lanes?

## Conditions

| Item | Value |
| --- | --- |
| cvw | `hw/cvw` `starbug-verilator` `db201dcc6`, `source scripts/env.sh` |
| Runs | `scripts/run_bench.sh runlist.txt …` on `starbug` (with `+STARBUG_VLIW_DEBUG`) and `rv32gc`; Spike (`--isa=rv32gc`) as the sequential reference (the hint is a NOP there) |
| Probes | `pc_probe/` (9 probes), `div_probe/` (12 variants); built like 1.9's `bundle_gap_probe` (GCC, `rv32gc`, cvw `crt.S`). Every bundle starts at a 64 B boundary (no line crossing); asm is `norvc` with raw 16-bit hints |

## Result 1: PC inside a bundle (`pc_probe`)

Each probe records: the `auipc` result or the `jal` link value relative to the probed instruction's own address; whether the companion member `addi t1, x0, 7` ran; how many 2-byte `c.addi t3, 1` "sled" entries just before the target ran (landing 2 B early runs one); whether the target and the fall-through ran.

| Probe | Spike = `rv32gc` RTL (sequential) | `starbug` RTL |
| --- | --- | --- |
| `auipc` in lane 0 | +0 | **−2** |
| `auipc` in lane 1 (illegal by contract) | +0 | **−6** |
| `auipc` in lane 3 (illegal) | +0 | **−14** |
| `jal ra` in lane 0, `addi` in lane 1 | link +4; `addi` skipped; target reached exactly | **link +0; `addi` executed; landed 2 B before the target** (sled 1) |
| taken `beq` in lane 0, `addi` in lane 1 | `addi` skipped; target exact | **`addi` executed; landed 2 B before the target** |
| not-taken `bne` in lane 0 | `addi` ran, falls through | same |
| `jal ra` in lane 1 (illegal) | jumps, link +4 | **no jump (falls through), but `ra` written** = hint + 2 |
| taken `beq` in lane 1 (illegal) | jumps | **no jump** |
| `auipc` without a hint (control) | +0 | +0 |

Logs: `logs/spike_pc_probe.log`, `logs/rtl_rv32gc_pc_probe.txt`, `logs/rtl_starbug_pc_probe.txt` (console text recovered from the debug log by removing the `STARBUGDBG` lines).

**Reading**: every lane of a bundle is given the **address of the hint** as its PC (`ifu.sv`: the bundle is fetched at `PCF` = hint address and the PC then advances by `BundleBytesF`; all lanes get the same `PCE`, `wallypipelinedcore.sv`). So:
- `auipc` in lane *k* returns (hint address) + imm, i.e. smaller than in sequential execution by 2 + the bytes of lanes 0..k−1.
- A taken branch or `jal` in lane 0 computes its target from the hint address: **2 B short**. The link value is `PCE + 2` (the hint is compressed), i.e. the jump's own address: a `call` would return to itself.
- The other members of a bundle with a taken branch in lane 0 **still execute**, although sequential execution skips them.
- In lanes 1–3 branches and jumps do not redirect fetch (branch path disconnected, as the contract says), but a `jal`'s link register is still written.

Since the fetch unit runs the same bytes sequentially when it declines a bundle (line crossing, uncached, IROM), **any bundle containing `auipc`, `jal`, `jalr` or a taken branch, in any lane, gives different results depending on whether it is accepted.** The team contract (`HARDWARE_CONTRACT.md` §3) and checker treat these as legal in lane 0 ("anything reading the PC is lane-0 only because every lane is fed the same PCE"); the probe shows lane 0 is affected too.

### Consequence for existing binaries (`tools/scan_lane0_pc.py`, `logs/scan_cmsis.txt`)

| Binaries | Bundles with a branch / jump / `auipc` member |
| --- | --- |
| LLVM baseline, 10 benchmarks | **0** (the packetizer treats them as barriers, 3.2) |
| Hand-scheduled CMSIS, 10 benchmarks | fir 6, dct4 9 each (incl. the 2 lane-1 `beqz` that `make verify` flags), biquad 1; lms, rfft 0. All are conditional branches (jump tables, loop exits), in lane 0 except dct4's two lane-1 `beqz` |

Example (`fir_f32_taps256_n128_vliw_wally.elf`): the bundle at `0x800003e6` is `beqz a6, 0x800004a6` (lane 0) + `li t6, 1` (lane 1), dispatching on `numTaps & 7`. With 256 taps `a6 = 0`, so the branch is taken. By the probe it lands on `0x800004a4`, which is the 2-byte `beqz a0, …` that ends the previous block; `a0 ≠ 0` there, so it falls through to `0x800004a6`, the intended target. And `li t6, 1` is a scratch value overwritten before use. The binary is correct **by coincidence of layout**, which is why the hand-scheduled runs pass (2.6). Not traced on RTL (the debug log of a 120k-cycle run is large); the inference rests on the probe and the disassembly.

## Result 2: dividers and multipliers in worker lanes (`div_probe`)

Cycles per loop iteration (body: 4 operations + `addi` + `bnez`; bundled variants add one hint). All 12 variants PASS against the C model on Spike, `rv32gc` and `starbug`.

| Variant | `starbug` scalar | `starbug` bundled | `rv32gc` scalar (bpred on) |
| --- | ---: | ---: | ---: |
| `div` + 3 adds; div in lane 0 / 1 / 3 | 25 | **22 / 22 / 22** | 23.15 |
| `div` + `rem` (lanes 1, 2) + 2 adds | 42 | **22** | 40.09 |
| 3 × `mul` (lanes 1–3) + add | 8 | **5** | 6.18 |
| `fdiv.s` (lane 1) + 3 adds | 16 | **13** | 14.12 |
| 4 adds (control) | 8 | **5** | 6.12 |

Logs: `logs/spike_div_probe.log`, `logs/rtl_rv32gc_div_probe.txt`, `logs/rtl_starbug_div_probe.txt`.

**Reading**:
- Integer divide, remainder, multiply and `fdiv.s` are **correct in every lane**.
- A divide **stalls the whole core** for its duration wherever it is (lane 0, 1 or 3 cost the same 22 cycles; ~17 more than the add-only control), as the ORed `DivBusyE` predicts. It does not stall *more* in a worker lane.
- **Two divides in one bundle overlap completely** (42 → 22 cycles): each lane has its own divider. Same for three multiplies (no extra cost over adds). The packetizer can therefore put independent divides in one bundle with a real gain; it does not model this (3.2), but nothing forbids it.

## Conclusions

1. **PC-relative and control-flow instructions are unsafe in any lane of a bundle**, not only in lanes 1–3. In lane 0 they see the hint address (−2 B), a taken branch also executes the rest of the bundle, and `jal` links its own address. The compiler is unaffected (they are barriers); the contract text, the checker rule and the hand-scheduled CMSIS code are not. The hand-scheduled binaries pass only because their mis-targeted branches happen to land on a harmless 2-byte instruction.
2. **Worker-lane dividers are correct and cost no more than lane 0**; two divides overlap. The open item "lane 1–3 div/rem stalls" is answered: core-wide stall, same length as scalar.
3. For phase 4 (candidates, not done): the checker should flag `auipc`/`jal`/`jalr`/branches in **any** lane; the contract text should be corrected.

## Reproduce

**Run first**: `2026-11-28-embench` (hand ELFs in `C/embench_starbug`) and `2026-11-28-coverage-ilp` (LLVM ELFs in `predict_off/embench_starbug`). The scan reads their outputs under `build/experiments/`.

```bash
source scripts/env.sh
E=experiments/2026-11-28-hw-constraints
make -C $E/pc_probe all dump; make -C $E/div_probe all dump
spike --isa=rv32gc $E/pc_probe/pc_probe.elf; spike --isa=rv32gc $E/div_probe/div_probe.elf
scripts/run_bench.sh $E/runlist.txt build/experiments/2026-11-28-hw-constraints/verilator -j 4
for p in pc div; do perl -0pe 's/STARBUGDBG[^\n]*\n//g' build/experiments/2026-11-28-hw-constraints/verilator/starbug__${p}_probe__${p}_probe.log | tail -20; done   # console text, contained in logs/rtl_starbug_<p>_probe.txt
H=build/experiments/2026-11-28-embench/C/embench_starbug                  # hand-scheduled: 2026-11-28-embench tools/build.sh
L=build/experiments/2026-11-28-coverage-ilp/predict_off/embench_starbug   # LLVM baseline: 2026-11-28-coverage-ilp tools/build_baseline.sh
python3 $E/tools/scan_lane0_pc.py $H/*/*_vliw_wally.elf $(ls $L/*/*_starbug.elf | grep -v _empty_) > $E/logs/scan_cmsis.txt
```
The `starbug` logs (~80 MB with debug lines) stay in `build/`; the console text is in `logs/`.
