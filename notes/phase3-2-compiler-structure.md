# Plan 3.2: structure of the Starbug LLVM compiler

English | [한국어](phase3-2-compiler-structure.ko.md)

Written: 2026-11-28. Source: `compiler/llvm-project` at the pinned commit `4a1edc71c7c9` (= tip of the fork's `codex/starbug-vliw` branch), files `llvm/lib/Target/RISCV/StarbugVLIW*.{cpp,h,td}` (2,377 lines) plus hooks in `RISCVTargetMachine.cpp`, `RISCVTargetTransformInfo.cpp`, `RISCVAsmPrinter.cpp`, `RISCVProcessors.td`, `RISCVFeatures.td`; the checker `compiler/starbug-llvm/tools/starbug_bundle_check.py`. Read only; nothing changed. Line numbers refer to the pinned commit.

## 1. Bottom line

- The compiler adds **two passes that matter**: a **packetizer** (forms bundles, inserts hints) that runs after register allocation, and a **layout pass** (splits or drops bundles that would cross a 64 B I-cache line) that runs last before emission. Everything else is tuning (loop unrolling preferences) or switched off (trace scheduler; machine pipeliner off in the team Makefile).
- The packetizer is a **greedy, basic-block-local list scheduler with no timing model**: the `starbug-vliw` CPU has `NoSchedModel`, and candidates are ranked by fixed heuristic scores, not by latencies. It reorders instructions only inside a block, never across a branch, call or PC-relative instruction.
- **Legality is enforced twice** (while building, and by a final gate that re-reads the emitted order) and a third time outside the compiler by the checker. The rules agree with the hardware contract; the checker's self-test passes (7/7).
- **Structural limits that 3.3 should look for in fir and lms**: one memory operation per bundle, loads may not move above stores (no alias analysis), no latency awareness, no bundling across blocks or with branches.
- **Things the code does not do although comments or docs suggest it**: the layout pass does not diagnose a missing `-mno-relax` (comment, line 31); `SpillPressureGuard` is set but never read; the unroll factor knob does not reach runtime-trip loops (they use LLVM's default runtime count, which is also 8).

## 2. Where the passes sit

In pipeline order (`RISCVTargetMachine.cpp`, CPU `starbug-vliw`):

| Stage | What runs | Starbug relevance |
| --- | --- | --- |
| Loop unrolling (IR) | `RISCVTTIImpl::getUnrollingPreferences` (`RISCVTargetTransformInfo.cpp:2811-2911`) | Starbug branch replaces the generic RISC-V preferences (§5) |
| Pre-RA | `StarbugVLIWTraceScheduler` (`:660`) | **Off** by default (`-starbug-vliw-enable-trace-scheduler=false`) |
| Pre-RA | MachinePipeliner (`:662-666`) | On by default for this CPU; **off** in the team Makefile (`-starbug-vliw-enable-machine-pipeliner=false`) |
| Post-RA | PostRA scheduler (`TunePostRAScheduler`) | Uses `NoSchedModel`: no latencies |
| `addPreEmitPass` (`:581-600`) | copy propagation, late branch opt, **`StarbugVLIWPacketizer`**, indirect-branch tracking, BranchRelaxation, MakeCompressible | Packetizer runs **before** instruction sizes are final. MakeCompressible only runs for `minsize` functions (`RISCVMakeCompressible.cpp:473`), so it cannot insert into a bundle in our builds |
| `addPreEmitPass2` (`:602-628`) | MoveMerge (Zcmp only), PushPop, ExpandPseudo, ExpandAtomicPseudo, unpack KCFI bundles, CFI inserter, **`StarbugVLIWBundleLayout`** (last) | Pseudos are packetizer barriers, so their expansion lands between bundles, not inside |
| AsmPrinter (`RISCVAsmPrinter.cpp:320`) | `STARBUG_BUNDLE_HINT` → `c.li x0, N` | Without Zca it would emit `addi x0, x0, N`, which the fetch unit does not recognise (bundles silently disappear); irrelevant for our `+c` builds |
| Assembler / linker | RVC compression; **linker relaxation (on by default)** | Relaxation deletes bytes after the layout pass and invalidates its offsets (§4) |

The hint is a pseudo (`StarbugVLIWInstrInfo.td`, `Size = 4` inherited from `Pseudo`, so branch relaxation over-estimates by 2 B per hint, which is the safe direction).

## 3. The packetizer (`StarbugVLIWPacketizer.cpp`, 1,077 lines)

### 3.1 Algorithm (`packetizeBasicBlock`, `:514-1077`)

For each basic block, walking from the top with a cursor `MII`:

1. **Barriers** end the packet in flight (`isBarrier`, `:534`): calls, terminators (all branches), pseudos, inline asm, instructions with unmodelled side effects, and PC-relative setup (`AUIPC` and anything with a PC-relocation operand) unless `-starbug-vliw-packetize-pcrel`. Debug instructions are stepped over (the ablation flag `debug-instrs-transparent`).
2. **Candidate search**: up to `PacketizerLookAhead` = 64 instructions ahead of the cursor, stopping at a barrier. A candidate must be hoistable to the cursor (`canHoistCandidate`, `:332`): no register dependence of any kind with the instructions it jumps over, no change to a memory base register, and the memory-order rule of `mayReorderAcross` (`:298`): **a store never moves across any memory op; a load never moves above a store** unless `-starbug-vliw-assume-no-memory-alias` (off).
3. **Packet compatibility**: no RAW or WAW with current members; WAR only if the packet is still exactly the original instruction order and the candidate is at the cursor (`:982`). The lane must be legal for its op class (§3.2); a memory op needs lane 0 and an LSU-free packet.
4. **Scoring** (`scoreCandidate`, `:866`): a fixed weighted sum. Biggest terms: how many more members could still join after this one (×24, by a simulated look-ahead `estimateAdditionalFill`), LSU anchor at an empty packet (+40, non-LSU at empty packet −20), MAC-chain patterns (load→mul +30, mul→add +34, add→store +18, found by scanning back up to 48 instructions), lane scarcity (+7 per lane the candidate cannot use, +12 if only one lane fits), non-zero lane (+10), loads (+12+6+2), mul/div (+6), pointer bump `addi r,r,imm` (+8). No latency, no critical path, no register pressure.
5. The winner is spliced to the cursor. The packet is **flushed** at 4 members, when no candidate exists, or at a barrier.
6. **Flush** (`:621`): if members are not mutually independent (RAW/WAW/WAR) and the packet is not the WAR-in-order kind, it is abandoned (no hint, order unchanged). The single lane-0-only member is moved to the front (lanes are assigned by position in hardware); two lane-0-only members → abandoned; a WAR packet that would need that move → abandoned. Single-instruction packets get no hint (`emit-single-hints=false`).
7. **Final gate** (`isPacketSafeToHint`, `:419`): re-reads the next N real instructions after the hint position and checks: all packetizable, at most one memory op and only at index 0, no lane-0-only op at index > 0, no RAW/WAW. If it fails, no hint is emitted; the code stays correct scalar.

### 3.2 Lane model (`StarbugVLIWConfig.cpp`, `classifyOpClass` `:208`)

| Op class | Lanes | Notes |
| --- | --- | --- |
| Load, Store | 0 only, one per bundle | `mayLoad`/`mayStore`; FP loads/stores included |
| Branch, call, return, terminator | barrier (never bundled) | |
| CSR, `Any` (unrecognised opcode) | 0 only | unrecognised → safe direction |
| ALU add/sub, shift, logic, compare, move (`LUI`, `C.LI`, `C.MV`) | 0–3, prefers 1–3 | |
| Mul/div/rem | 0–3 | no MDU contention model (contract §6 mentions `MDUStallD`) |
| FP arithmetic, FP↔int moves/converts/compares | 0–3 | any operand in FPR16/32/64 |
| `fdiv`, `fsqrt` | 0–3 | own class; core-wide stall not modelled |

Ablation `-starbug-vliw-packetize-fp=false` turns FP into `Any` (lane 0 only).

### 3.3 What this means for performance

- **Memory**: at most one load or store per bundle, and loads cannot pass stores. A loop body with k memory ops needs at least k bundles per iteration; in lms (loads and stores in the same loop) the store also fences the next loads.
- **No timing**: an `fmadd` and its consumer can land in consecutive bundles; the stall then comes from the pipeline, which the compiler does not see. Hand scheduling can interleave independent chains by latency; the packetizer only by its score.
- **Block-local and branch-free bundles**: every loop back-edge branch ends a packet, and nothing moves across it (no modulo scheduling; the pipeliner is off). The team's 03-compiler §7 lists the same three gaps.
- **Greedy**: one pass, no backtracking. A choice that fills this packet can starve the next.

## 4. The layout pass (`StarbugVLIWBundleLayout.cpp`, 402 lines)

- **Runs last** (after pseudo expansion), aligns every function that has a hint to 64 B (`align-bundled-functions`), then walks the function computing byte offsets from a size model.
- **Size model** (`predictedSize`, `:135`): `getInstSizeInBytes`, which already returns 2 for compressible instructions, with three corrections: `PseudoBR` → 2 (`c.j`), `PseudoRET` → 2 (`c.jr`), and `BEQ`/`BNE` against `x0` with a `GPRC` source → 2 **only if predict is on**. The ±256 B range limit of `c.beqz`/`c.bnez` is not modelled, so with predict on a far branch is counted 2 B short, and with predict off every near `beqz`/`bnez` is counted 2 B long. This is the "unresolved part" of 03-compiler §4.4.
- **Repair** (`repairFirstStraddle`, `:212`): at the first bundle whose hint + members cross a line, plan greedy groups of ≥ 2 members that fit (`planGroups`, `:165`), and replace the hint by one hint per group if that lowers the issue-cycle count (cost model: a declined bundle = 1 + N cycles, a group = 1, a leftover member = 1). Otherwise the hint is dropped. Instructions never move; only hints are moved, split or removed. Then the whole function is re-walked (budget 4 × number of hints).
- **Assumptions it cannot check**: final sizes equal the model (branches, above), and no bytes are deleted later. The header comment says "`-mno-relax` is required, and diagnosed if missing", but **no diagnostic exists** in the pass (searched for `relax`). The team Makefile does not pass `-mno-relax`, so in all team and baseline builds linker relaxation can shift code after the pass (calls `auipc+jalr` → `jal`); calls are barriers, so this only moves bundles, it cannot make one unsafe.

So straddles left in the baseline (fir 5 in `arm_fir_f32`, 2.7) can come from the branch-size model, from linker relaxation, or from groups the cost model chose to leave; 3.3 can tell which by comparing the pass's predicted offsets (`-starbug-vliw-bundle-layout-verbose=1`) with the linked addresses.

## 5. Unrolling (`RISCVTargetTransformInfo.cpp:2811-2911`, `StarbugVLIWConfig.cpp`)

- For this CPU the Starbug branch **replaces** the generic RISC-V unroll preferences and always enables partial, runtime and upper-bound unrolling, remainder unrolling and unroll-and-jam.
- The knobs `unroll-factor` (8), `max-unroll` (16) and thresholds are applied **only** to loops with a constant trip count, ≤ 4 blocks, ≤ 2 exits, no calls and no vector ops (`EnableAggressiveConstUnroll`). `force-unroll` (default **true** in the `cl::opt`, **false** in the team Makefile) would additionally force the count.
- Runtime-trip loops (all CMSIS kernels) get LLVM's own `DefaultUnrollRuntimeCount`, which is **8** (`LoopUnrollPass.cpp:206`). This explains 3.1 (c): changing the factor cannot change these binaries, and the "knee of 8" coincides with LLVM's default.
- `UnrollPolicy::SpillPressureGuard` is set to true but **read nowhere**; there is no spill guard. `-starbug-vliw-assume-disjoint-memory` is only an alias of `assume-no-memory-alias`.

## 6. The checker (`starbug_bundle_check.py`)

- Independent of the compiler: it decodes the linked ELF with objdump, finds every `c.li x0, N` (1 ≤ N ≤ 4, as `ifu.sv`), takes the next N instructions and checks: N ≤ 4 and N members present; no lane-0-only class (load, store, branch, jump, system, atomic, `AUIPC`, unknown) at index > 0; at most one memory op and only at index 0; no RAW, no WAW. WAR and line straddles are warnings.
- Not checked: a branch target in the middle of a bundle (harmless: the fetch unit runs scalar from there, contract §4.1), MDU or FP-divider contention (performance only), and whether a WAR bundle kept its original order (cannot be known from the binary).
- Self-test (`tools/test/run_tests.sh`, run on a scratch copy because it writes `bundles.o` next to itself): **7/7 pass**, exactly 5 unsafe bundles detected.
- The LLVM unit test `starbug-vliw-packetizer.ll` was **not run**: it needs `FileCheck`, which our LLVM build does not contain, and building that target was refused by the session's permission check. Pending the user's decision.

## 7. Inputs for 3.3 and phase 4

| Question for 3.3 | Where the answer comes from |
| --- | --- |
| lms 0.854 of hand: memory ordering (store fences loads) or single LSU? | count memory ops per loop iteration vs bundles per iteration, hand vs LLVM |
| fir: FP latency (no timing model) or LSU? | RTL cycles per iteration vs bundles per iteration (`bundle_trace`) |
| Remaining straddles: branch model, relaxation, or cost model? | layout-pass verbose offsets vs linked addresses |
| Would `assume-no-memory-alias` help lms? | option exists; a measurement, not a code change (correctness must be checked: CMSIS lms reads and writes different arrays) |
