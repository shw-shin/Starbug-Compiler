# Starbug Material Summary

Nov 25, 2026 · @Seunghwan Shin

English | [한국어](starbug-summary.ko.md)

## At a Glance

Starbug is a **hint-based 4-wide VLIW** built by a Rice ECE team (Leo Marek et al., advisor Ray Simar). The 16-bit RISC-V HINT `c.li x0, N` groups the following N (1–4) instructions into one bundle; on an ordinary RISC-V core it is a NOP, so binary compatibility is preserved. The hardware modifies the fetch/decode of CORE-V Wally and widens it to 4 lanes. An LLVM back end already exists and reaches 95.6% of hand-scheduled performance.

| Folder | What it is | Weight for reproduction / compiler work | Local copy status |
| --- | --- | --- | --- |
| `cvw-main` | Starbug RTL (Wally fork) | **Core**: the ground-truth hardware and execution environment | Integer-only version. Submodules and FPGA tcl missing |
| `starbug-llvm-main` | Docs, checker, and benchmarks for the LLVM compiler | **Core**: hardware contract and list of improvement tasks | `llvm-project` submodule is empty |
| `starbug-benchmarks-main` | dp, fir, fft integer kernels (C + hand-scheduled `.S`) | High: comparison baseline | Complete. Paths are hardcoded |
| `starbug-fp-docs-main` | Two team reports (March and October 2026) | High: summary of the spec and latest results | Complete |
| `rvr-starbug-main` | MPACT-RiscV fork ISA simulator | Low: early prototype. Semantics differ from the RTL | Contains a build-failure log |
| `leomarek.github.io-main` | Personal site and 2-page CASS abstract | Reference: concept explanation and early numbers (1.5–4×) | — |
| `starbugtrafficdemo-main` | 3D analogy animation for presentations | None | — |

## Relationships Between Folders

&#91;embedded content: Relationships between folders · compile→check→run flow\]

The five repositories above are linked through code. Both cvw and rvr-starbug reference starbug-benchmarks as a submodule, and the starbug-llvm docs and checker were written against the cvw RTL (`lm/fp` branch). rvr-starbug is an early prototype not referenced by any other repository.

The chronological order is as follows.

1. The ISA was modeled in MPACT (rvr-starbug).
2. The cvw RTL was implemented, and hand-scheduled integer kernels achieved 1.2–1.5× (Spring 2026 report).
3. FP lanes were added and the LLVM back end was built (October 2026 midterm report).

## Starbug Architecture Essentials: The Contract the Compiler Must Honor

Starbug is a **hint-based 4-wide VLIW** that attaches 4 lanes to the RV32 Wally core. The hardware performs no hazard checking within a bundle at all, so all responsibility for safety lies with the compiler. The following is the result of cross-checking `starbug-llvm-main/docs/HARDWARE_CONTRACT.md`, the midterm report, and the cvw RTL.

### Bundle Format

```
[c.li x0, N : 16-bit hint] [instr 1] ... [instr N]     N = 1..4, each instr 16 or 32 bits
 op=01, funct3=010, rd=0, imm={instr[12], instr[6:2]}
```

- On an ordinary RISC-V core the hint is a NOP, so the same binary runs unchanged.
- There is no padding or stop bit, and bundles shorter than 4 are allowed. RVC (compressed) instructions may be placed inside a bundle.

### Per-Lane Capabilities

| Lane | ALU·MUL/DIV | Load/store·AMO | Branch·jump | CSR·fence·ecall | AUIPC and other PC-relative | FP |
| --- | --- | --- | --- | --- | --- | --- |
| 0 | Yes | Yes (1 per bundle) | Yes | Yes | Recommended outside bundles | Yes |
| 1–3 | Yes (div stall not tracked in local RTL) | **No, silently ignored** | No | No | No | Only on the `lm/fp` branch |

### Intra-Bundle Dependency Rules

| Dependency | Allowed | Reason |
| --- | --- | --- |
| RAW (a later instruction reads an earlier result) | Forbidden | All lanes read in the same cycle and there is no intra-bundle forwarding → silent wrong results |
| WAW (two writes to the same rd) | Forbidden | No register-file write priority |
| WAR | Allowed | But program order must be preserved, because a rejected bundle executes sequentially |

The integer and FP register files are checked separately. Hazards between bundles are handled by the hardware via forwarding and stalls.

### When the Hardware Rejects a Bundle (sequential execution, no error)

- When N is 0 or 5 or more
- When the hint and its members do not fit within a single **64-byte I-cache line**
- Uncached regions, IROM, spill fetch
- When a branch target is in the middle of a bundle

On rejection only performance is lost; results remain correct. Therefore the compiler must form bundles that are "correct whether run in parallel or sequentially."

### Discrepancies Between Sources (watch out when reproducing)

| Item | Content by source |
| --- | --- |
| Integer register file ports | CASS abstract says 12R/4W; local RTL and midterm report say 8R/4W (2R per lane) |
| FP | F/D disabled in the local cvw starbug config. The `lm/fp` branch has an FPU per lane, and fdiv/fsqrt stall the entire core |
| Intra-bundle semantics | MPACT simulator executes sequentially (later sees earlier results); RTL reads simultaneously |
| Upper bound on N | MPACT has no limit (effectively 31); RTL is 1–4 |
| Cycle model | MPACT counts 1 bundle = 1 cycle; RTL is the real pipeline (including stalls) |

**Conclusion**: The ground truth is the cvw RTL and `HARDWARE_CONTRACT.md`. It is safer to use MPACT results for reference only.

## starbug-llvm-main: LLVM Compiler Workspace

This folder holds the **surrounding material** (docs, verification tools, benchmarks, scripts) for the Starbug compiler, a modified LLVM RISC-V back end. **The actual compiler source, `llvm-project/`, is an empty submodule.** To reproduce, you need the `codex/starbug-vliw` branch of [leomarek/llvm-project](https://github.com/leomarek/llvm-project) (commit `4a1edc71c7c9` per the docs). The build output's version string is clang 23.0.0git.

### Subfolders

| Path | Contents |
| --- | --- |
| `docs/HARDWARE_CONTRACT.md` | **The most important document.** Bundle rules read out of the RTL (lane constraints, hazards, rejection conditions) |
| `docs/paper/01–08` | Drafts for paper resubmission. 03-compiler, 04-hardware, 07-reproduction, 08-open-questions are the key ones |
| `docs/*_PLAN.md` etc. | Back-end plan, compiler flow diagram, ILP strategy, EMBENCH DSP comparison |
| `llvm-overlay/` | Early skeleton code (Packetizer, Config, .td). README states "not a finished patch". Does not compile as-is |
| `scripts/` | Scripts to apply the overlay and clone/cmake-configure upstream LLVM |
| `toolchain/clang-vliw.mk` | Makefile include that uses Starbug clang instead of GCC for the VLIW target |
| `tools/` | `starbug_bundle_check.py` (ELF bundle safety checker), `starbug_isa.py` (decoder), `starbug_profile.py` (Spike PC-histogram profiler), `starbug_straddle.py`, 8 tests |
| `bench/` | 13 integer kernels (aes\_sbox, crc32, fir, matmul, sort, etc.), mcycle harness, `run_bench.py`, `sweep.py`, `results.json` |
| `starbug-tests/` | 3 C kernels (dot\_product, fir\_filter, matmul) and precompiled `.s` |
| `example.S` | Dot-product example with hints inserted by hand into GCC output |

### Compiler Structure (inside the fork, per the docs)

Selected with `-mcpu=starbug-vliw` (or `-mattr=+starbug-vliw`). The code lives in `llvm/lib/Target/RISCV/Starbug*`.

1. **TTI unroll policy**: unroll factor 8 (max 16). Going larger causes spills, and spills are serialized onto lane 0.
2. **StarbugVLIWTraceScheduler**: hot trace formation.
3. **StarbugVLIWPacketizer**: after register allocation, forms packets per basic block and inserts a `STARBUG_BUNDLE_HINT len` pseudo-instruction before each packet.
4. **StarbugVLIWBundleLayout** (`addPreEmitPass2`): splits bundles that straddle a 64-byte I-cache line.
5. **AsmPrinter**: emits the pseudo-instruction as `c.li zero, N`.

Key `-mllvm` options: `-starbug-vliw-lanes`, `-lane-op-classes`, `-emit-single-hints`, `-force-unroll`, `-unroll-factor`, `-packetize-fp`, `-allow-intra-packet-war`, `-bundle-layout`, `-icache-line-bytes=64`, `-enable-machine-pipeliner`.

### Build and Usage

- Build: Ninja, Release, `LLVM_ENABLE_PROJECTS="clang;lld"`, `LLVM_TARGETS_TO_BUILD=RISCV`, `ninja -j3 clang llc`. On 8 cores/31GB, larger -j values died from running out of memory.
- Compile: `clang --target=riscv32-unknown-elf -march=rv32imac -mcpu=starbug-vliw -mabi=ilp32 -O3 -S in.c`
- `bootstrap-llvm-fork.sh` clones upstream LLVM, not the fork, so it must not be used as-is.
- Hardcoded paths such as `/Users/leomarek/...` and `/rs23/...` must be changed.

### Results

- `bench/results.json`: static numbers only. ILP 1.05–1.18, bundle coverage 8–27%, 0 unsafe bundles. The 13 kernels have never been run on the RTL.
- Cycle results for the 5 DSP kernels are tabulated in the starbug-fp-docs section (geomean 1.402×, 95.6% of hand scheduling).

## rvr-starbug-main: Forked ISA Simulator (MPACT)

rvr-starbug is a fork of Google's **MPACT-RiscV** functional simulator, modified to decode and execute VLIW bundles. There is no compiler or assembler. The README itself says "The VLIW sim is WIP".

### Origin and Composition

- **upstream**: google/mpact-riscv (Apache 2.0). The name in `WORKSPACE` is `com_google_mpact-riscv`. mpact-sim is pinned at commit `ced9aa21…`.
- **Build environment**: Bazel 7.1.2, clang, C++17, `--noenable_bzlmod` (WORKSPACE mode). The author worked on an Apple-silicon Mac.
- `benchmarks/` is a **git submodule pointing to `leomarek/starbug-benchmarks`, but it is empty**. The sibling folder `starbug-benchmarks-main` holds its contents.
- The root `data.S` and `fail.txt` are empty files, and `error.txt` contains only a single path line.

### Files Added or Modified for Starbug

| File | Role |
| --- | --- |
| `riscv/riscv32_vliw_decoder.cc/.h` | On encountering the `c.li x0, imm6` HINT, decodes the following N instructions as children and groups them into one bundle |
| `riscv/riscv32g.isa` lines 1015–1017 | Replaces the semfunc of `cli_hint` from NOP to `RiscVExVLIW` |
| `riscv/riscv_i_instructions.cc` lines 337–375 | `RiscVExVLIW`: executes child instructions **in order** |
| `riscv/rv32_vliw_sim.cc` | Simulator main using the VLIW decoder (copy of `rv32g_sim.cc`) |
| `riscv/riscv32_vliw_encoding.*` | Identical to `riscv32g_encoding.*` |
| `riscv/BUILD` | `riscv32_vliw_decoder` library and `rv32_vliw_sim` binary targets |

### Bundle Format as Confirmed Here

- **Header**: 16-bit RVC HINT `c.li x0, imm6` (CI format, funct3=010, rd=0, op=01). imm6 = number of following instructions. Since it is a signed 6-bit value, the effective range is 1–31.
- **Structure**: `[2-byte header][N ordinary RV32 instructions]`. The logs show 22 bytes for N=5 and 10 bytes for N=2.
- **No slot constraints**: no width limit, no per-slot units, no latency model. Registers are the standard x0–x31, f0–f31.
- **Semantic difference**: children execute sequentially, so a later instruction in a bundle sees the result of an earlier one. This differs from true VLIW "simultaneous read" semantics.
- **Cycle measurement**: `mcycle` increments by 1 per top-level instruction, so one bundle counts as one cycle (`riscv_top.cc` around lines 243, 307).
- In the scalar simulator (`rv32g_sim`), the header is a NOP and the instructions in the bundle execute one by one. This is the basis for binary compatibility.

### Build, Run, and Leftover Logs

- Build: `bazel build ...:all` (`--macos_sdk_version` required on macOS)
- Run: `bazel run //riscv:rv32_vliw_sim -- --semihost_arm <elf>`
- `build_output.log`: build failure on darwin\_arm64. The protobuf generated code and runtime versions did not match.
- FIR run results left in `riscv/test*.out`:

| Version | Cycle count |
| --- | --- |
| VLIW (`fir_test_vliw.elf`, 7 bundles) | 1,791,376 |
| Scalar | 1,842,564 |
| Empty baseline | 1,503,229 |

Subtracting the empty baseline, the FIR kernel alone takes about 339K cycles scalar and about 288K VLIW, i.e., about 1.18× in this log. `script_runner_errors.log` records many fir and dp runs ending with exit codes 255/8/2, with no cause recorded.

### Known Defects

- `riscv32_vliw_decoder.h` uses the same header guard and class name (`RiscV32Decoder`) as the original, so the two decoders cannot be linked into one binary.
- It prints `LOG(INFO)` on every decode, producing very large output.
- Zero or negative counts and nested headers are not handled. Only RV32 supports VLIW.
- Whether it matches the bundle format of the cvw hardware cannot be determined from this folder alone.

## cvw-main: Starbug Hardware (RTL)

cvw-main is a copy of OpenHW CORE-V Wally (RV32/64, in-order 5-stage pipeline), and **Starbug is implemented in actual RTL** here. However, this copy is an **integer-only version** (F/D disabled in the starbug config). The FP version that the starbug-llvm docs use as their reference is on the `lm/fp` branch (commit `a3daf96b4`) of [rvru/cvw](https://github.com/rvru/cvw).

### Files Changed for Starbug

| File | Changes |
| --- | --- |
| `src/ifu/ifu.sv` | Hint detection, extraction of up to 4 instructions from an I-cache line, 4 added decompressors (RVC allowed inside bundles), PC advanced by the bundle length |
| `src/wally/wallypipelinedcore.sv` | 4 IEU and 4 MDU instances, lane mux (empty slots are NOPs), cross-lane forwarding wiring, stalls ORed into a single hazard unit |
| `src/ieu/regfile_widened.sv` (new) | Integer register file with 8 read (2 per lane) / 4 write ports. If two lanes write the same rd, the result is undefined |
| `src/ieu/datapath.sv`, `controller.sv`, `ieu.sv` | Cross-lane forwarding (M→W priority), D–E RAW checks, load-use·MDU·CSR stalls |
| `src/cvw.sv`, `config/shared/parameter-defs.vh` | `STARBUG_SUPPORTED` parameter |
| `config/starbug/config.vh` (new) | RV32 IMA + Zicsr, Zifencei, Zicond, Zba/Zbb, Zca/Zcb. F/D off and branch predictor off. I-cache/D-cache 4-way × 4KiB, 64-byte lines |
| `config/derivlist.txt` | `fpgastarbug` derived configuration for FPGA |
| `fpga/generator/Makefile` | `starbug` (VCU108, xcvu095, 50MHz) and `starbug-code CODE=<bench>` targets |
| `examples/C/forwarding_probe/` | Assembly probe and expected values for verifying bundle-boundary hazards |
| `fpga/loadable_programs/{dp,fft,fir_filter}` | Symlinks pointing to the hand-scheduled kernels in starbug\_benchmarks |

- The `starbug/` folder contains only an empty `be/` directory.
- `diff.txt` is an old intermediate diff, so look at the actual sources instead.

### Behavior Confirmed in the Local RTL

- Only lane 0 is connected to the LSU, branch redirect (`PCSrcE`), CSR, and FPU. `ReadDataW_1..3` are declared but never driven.
- Within a bundle, all slots read in the same cycle ("read everything, then write"). There is no intra-bundle hazard checking.
- Hazards between bundles, and between bundles and scalar instructions, are handled by forwarding and stalls. All lanes stall together as a unit.
- `PCE` inside a bundle is the hint's address. Therefore AUIPC, JAL, and branches inside a bundle use the wrong PC.
- Multi-cycle division in lanes 1–3 does not trigger a stall (`DivBusyE` reflects lane 0 only).

### Build and Simulation

- Environment: Linux (Ubuntu 22.04/24.04, RHEL 8/9). `bin/wally-tool-chain-install.sh` installs riscv64 GCC, Verilator, Spike, Sail, etc. Then `source setup.sh` sets the `RISCV` and `WALLY` environment variables.
- Simulation: `wsim starbug --elf prog.elf --sim verilator` (or `questa`). Whether Verilator accepts the starbug config as-is is unconfirmed.
- Common bare-metal files: `examples/C/common/` (crt.S, syscalls.c, test.ld). The `*-wally` targets of starbug-benchmarks use these.
- **Missing from this copy**: all of `fpga/generator/*.tcl`, every `addins/*` submodule (embench-iot, coremark, riscv-arch-test, etc.), the `examples/C/starbug_benchmarks` submodule, and `examples/C/embench_starbug` mentioned in the llvm docs. For reproduction it is better to re-clone from GitHub with `--recursive`.

## starbug-benchmarks-main: Hand-Scheduled Integer Benchmarks

This folder contains 3 integer kernels (dp, fir\_filter, fft), each as C scalar, an empty function, and **VLIW assembly with hints inserted by hand**. Both rvr-starbug and cvw reference this repository as a submodule. There is no FP or intrinsics; the only Starbug-specific element is the `c.li x0,N` hint.

### Common Structure

- `*_main.c` (driver), `*_scalar.c` (C baseline), `*_empty.c` (empty function for measuring driver overhead), `*_vliw*.S` (GCC `-O3 -funroll-loops` output with hints inserted by hand), `gen_data.py` (random data → `data.S`), `link.ld`, `Makefile`, `profile.py`
- `requirements.txt` lists only numpy, but `profile.py` also uses matplotlib.
- `hello_rv32i.elf` is a generic test binary unrelated to Starbug.

### Makefile Targets = Three Execution Paths

| Target | Compiler / options | Runs on |
| --- | --- | --- |
| `scalar`, `vliw`, `empty` | riscv64 GCC, `rv32imac`, semihost | rvr-starbug's MPACT simulator |
| `*-wally` | riscv64 GCC, `rv32gc`, requires cvw's `examples/C/common` | cvw RTL (`wsim --sim questa starbug`) |
| `starbug-compile` | Starbug clang `-mcpu=starbug-vliw -march=rv32imac_zicsr -O3`, linked with GCC | cvw RTL |

### Per-Benchmark Contents

| Folder | Computation | Primary VLIW file | Notes |
| --- | --- | --- | --- |
| `dp` | Cumulative dot product (stores every prefix) | `dp_vliw_basic.S` (hints 2, 4) | The comment "NEED TO CHANGE IF 2 LSU" confirms the single-LSU constraint. Warning about compiler miscompilation depending on unroll settings |
| `fir_filter` | 16-tap integer FIR | `fir_filter_vliw_unrolled.S` (hints 2–4) | Older `.S` files use N=5–7 hints and are rejected by current HW. n\_taps=5 in `gen_data.py` does not match the 16 in C |
| `fft` | Radix-2 integer FFT, Q30, CORDIC twiddles | `fft_vliw_cordic.S` (about 50 hints) | Includes a GCC assembly annotation script. No result logs |

### Leftover Cycle Records from MPACT (length 8192)

| Kernel | VLIW | Scalar | Empty function |
| --- | --- | --- | --- |
| dp | 16,152,028 | 16,608,748 | 12,635,148 |
| fir\_filter | 16,483,140 | 16,328,186 | — |

Most of the total time is taken by the driver (printf, etc.). Looking at the dp kernel alone, it is about an 11–14% reduction; for fir, VLIW is actually slower in this log. There are records of rebuild failures, so some logs may be stale.

Hardcoded paths (`/rs23/lnm7/...`, `/opt/homebrew`) must be changed.

## starbug-fp-docs-main: Two Team Reports

This folder contains two reports from the Starbug team (Leo Marek and 4 others, advisor Ray Simar). The second one, the October 2026 midterm report, is **the most concise summary of the current hardware contract and LLVM compiler performance**.

| Document | Date | Key points |
| --- | --- | --- |
| `STARBUG_Writeup_594.pdf` (source `EuCAP2016_template.tex`) | 2026-03 | "Midterm Progress Toward Floating-Point Parallelism". Integer VLIW results and FP extension plan |
| `midterm_report/main.tex`, `STARBUG_Midterm_Report.pdf` | 2026-10 | "Compiling C for a Hint-Based VLIW: An LLVM Back End for STARBUG". LLVM back end and evaluation |

### Writeup 594 (March 2026)

- Speedups of hand-scheduled integer kernels over scalar: Dot Product 1.51×, FIR 1.38×, FFT 1.22×.
- FP extension plan: extend the FP register file, FP decode/routing, and study how many lanes need an FPU. FP dot product shows diminishing returns, about 1200→850ns going from 1→4 FPU lanes (values read from a figure).

### Midterm Report (October 2026)

- **Hardware**: only lane 0 is a complete unit with ALU, MDU, FPU, LSU, branch, and CSR. Lanes 1–3 have only ALU, MDU, and FPU. The integer RF is 8R/4W, and the FP RF is 3R/1W per lane.
- **Compiler**: consists of a post-register-allocation packetizer, a line-aware bundle layout pass, an unroll cap of 8, and a standalone ELF bundle checker. Per CRediT, written by Leo.
- **Evaluation method**: 5 CMSIS-DSP float32 kernels were built three ways: GCC -O3 scalar, hand-scheduled, and Starbug LLVM. Cycles were measured with Questa RTL `mcycle`, coverage and ILP with Spike PC histograms, and correctness with SNR.

Speedup over scalar (×):

| Kernel | Hand-scheduled | Starbug LLVM |
| --- | --- | --- |
| fir | 1.917 | 1.846 |
| biquad | 1.505 | 1.479 |
| lms | 1.685 | 1.439 |
| dct4 (fails SNR) | 1.274 | 1.180 |
| rfft512 | 1.091 | 1.167 |
| **Geomean** | **1.465** | **1.402** |

- The compiler recovered \*\*95.6%\*\* of the hand-scheduling gain, and beat hand scheduling on rfft512.
- 4 of the 10 hand-scheduled binaries contained illegal bundles; none of the 10 compiled ones did.
- Ablation: ignoring DBG\_VALUE fixed the problem of `-g` blocking bundling, taking biquad from 40→144; allowing FP on worker lanes gave 69→155; allowing WAR took cfft\_radix8 from 195→237 (number of bundled instructions). The layout pass gives +1.98%.
- The raw figure data `llvm_results/paper/02-results.md` and the CMSIS-DSP kernel sources are not in this folder.

## starbugtrafficdemo-main · leomarek.github.io-main

Neither folder contains code needed for reproduction. The website and CASS abstract are primary sources containing Starbug's official concept explanation and performance numbers; the traffic demo is an analogy animation for presentations.

### starbugtrafficdemo-main: Presentation Visualization

- **What it is**: a "Toll Plaza Flow" scene built with Three.js + Vite + TypeScript. Each car represents one instruction. The left side has 4 "VLIW / PARALLEL ISSUE" booths, the right side 1 "STANDARD / SERIAL ISSUE" booth.
- **Architecture information**: almost none. Only the issue width of 4 (`LaneMode = 1 | 4`) matches Starbug.
- **Hint of slot asymmetry**: booth 0 is `universal`, booths 1–3 are `carOnly`, and trucks can use only booth 0 (`src/game.ts` around lines 638, 945–955). This may be an analogy for "only one slot handles every instruction," but it is a guess not confirmed by the RTL.
- **Not modeled**: dependencies, pipeline, real latency, encoding.
- **Running**: Node 20+ → `npm install` → `npm run dev` → http://localhost:5173.

### leomarek.github.io-main: Personal Website + Abstract

- **Paper**: "Exploiting RISC-V Hint Instructions for Lightweight VLIW Execution" (`starbug.html`, `STARBUG_Abstract_CASS.pdf`, 2 pages).
- **Authors (Rice ECE)**: Leo Marek, Gregory Chekler, Jing Jing Chen, Elliot Chae, Ethan Carr, advisor Ray Simar.
- **Key idea**: static scheduling information is carried in RISC-V's reserved **HINT instructions**. On an ordinary RISC-V core they execute as NOPs, while Starbug hardware reads them as bundle/dependency information and issues multiple instructions simultaneously without hazard detection. Full binary compatibility with RISC-V is therefore preserved.
- **Hardware**: based on CVW (Wally), with **only the fetch and decode stages modified**. 4-wide, 4 integer datapaths, register file with 12 read / 4 write ports. FP is not mentioned.
- **Verification flow**: ISA and bundle formation verified with the Google MPACT simulator (rvr-starbug) → modified CVW RTL verified with Questa and Verilator → FPGA synthesis in progress (board unspecified).
- **Evaluation**: FFT, IIR, FIR, Dot Product (part of Embench DSP) written as **hand-scheduled assembly** and compared against scalar RISC-V built with GCC. **1.5–4× speedup** in simulator cycle counts.
- **Linked repositories**: [rvru/rvr-starbug](https://github.com/rvru/rvr-starbug), [rvru/cvw](https://github.com/rvru/cvw). starbug-llvm is not mentioned on the site.
- **Information not in these two folders**: HINT bit encoding, bundle boundary rules, per-slot functional unit constraints, number of memory ports → must be confirmed from the cvw RTL and the rvr-starbug decoder.

## Starbug Reproduction Roadmap

Most submodules in the local folders are empty, so they do not reproduce as-is. Reproduction starts by **re-cloning the GitHub originals on Linux**. The recommended environment is Ubuntu 22.04/24.04 with 32GB or more of memory; on Windows, use WSL2.

### Required Repositories and Versions

| Component | Repository | Branch / commit |
| --- | --- | --- |
| Hardware RTL | [rvru/cvw](https://github.com/rvru/cvw) | `lm/fp` / `a3daf96b4` (includes FP) |
| Compiler | [leomarek/llvm-project](https://github.com/leomarek/llvm-project) | `codex/starbug-vliw` / `4a1edc71c7c9` |
| Benchmarks | [leomarek/starbug-benchmarks](https://github.com/leomarek/starbug-benchmarks) | `56535e3` |
| ISA simulator (optional) | [rvru/rvr-starbug](https://github.com/rvru/rvr-starbug) | — |
| Checker and docs | Local `starbug-llvm-main` | — |

### Steps

1. **Install the toolchain**: use cvw's `bin/wally-tool-chain-install.sh` to install riscv64-unknown-elf GCC, Verilator, Spike, and elf2hex. Then set `RISCV` and `WALLY` with `source setup.sh`.
2. **Clone cvw**: use `git clone --recursive` to fetch the submodules too (addins, starbug\_benchmarks).
3. **Check the scalar baseline**: run `wsim rv32gc` to confirm that standard Wally works.
4. **Check Starbug with hand-scheduled bundles**: run `examples/C/forwarding_probe` and the benchmarks' `vliw-wally` target with `wsim starbug --elf ...` and compare against expected values. Use Verilator if Questa is unavailable. Whether the starbug config runs on Verilator is the first verification point.
5. **Build the LLVM fork**: `cmake -G Ninja -DCMAKE_BUILD_TYPE=Release -DLLVM_ENABLE_PROJECTS="clang;lld" -DLLVM_TARGETS_TO_BUILD=RISCV`, then `ninja -j3 clang llc`. Reduce -j if memory is insufficient.
6. **C → Starbug binary**: compile with `clang --target=riscv32-unknown-elf -march=rv32imac_zicsr -mcpu=starbug-vliw -mabi=ilp32 -O3`, and link with GCC and cvw's `examples/C/common/test.ld`.
7. **Static checking**: run `tools/starbug_bundle_check.py <ELF> --objdump $RISCV/bin/riscv64-unknown-elf-objdump --warnings`. A nonzero exit code means there are unsafe bundles.
8. **RTL run and measurement**: measure `mcycle` with `wsim starbug --elf ...` and compare against scalar. Check coverage with Spike and `starbug_profile.py`.
9. **Compare against target numbers**: the midterm report's DSP geomean of 1.402× (LLVM) and 1.465× (hand-scheduled).

### Possible Sticking Points

- **Questa license**: the authors' cycle measurements are Questa-based. Check whether you have access to the Rice server (`/rs23` per the paths).
- **CMSIS-DSP kernels and `examples/C/embench_starbug`**: not in the local folder, but present on the `lm/fp` branch (`hw/cvw/examples/C/embench_starbug` in the workspace clone, checked 2026-11-27).
- **Hardcoded paths**: `/Users/leomarek/...` and `/rs23/lnm7/...` must be changed.
- **rvr-starbug build**: there is a record of protobuf version conflicts. Low priority, since it is not the ground truth.
- **FPGA**: the tcl files are missing and a VCU108 board is required, so it is not essential for the compiler task.

## From a Compiler-Work Perspective: Room for Improvement

The compiler already exists (LLVM fork, 95.6% of hand scheduling). So rather than "building from scratch," the realistic task is **to reproduce this fork and then fill in one of the gaps below**. The list is collected from `starbug-llvm-main/docs/paper/03-compiler.md` §7–8, `08-open-questions.md`, and the midterm report.

| Improvement candidate | Current problem | Evidence / expected effect |
| --- | --- | --- |
| Branch size model (layout pass) | BEQ/BNE size (2 or 4 bytes) is estimated statically, so 0–45 bundles per benchmark still straddle a line | The docs call this "the most valuable remaining work". Fixed-point iteration like BranchRelaxation |
| Handling linker relaxation | The linker shrinks code after layout, breaking offsets | `-mno-relax` costs about 6% on fir alone |
| Modulo scheduling | MachinePipeliner is disabled and may miscompile at defaults | For fir and lms the single LSU is the bottleneck. lms trails hand scheduling by 17% |
| Bundling across basic blocks | The packetizer works only within a block | biquad ILP is 2.14 compiled vs. 2.61 by hand. Needs superblock/trace scheduling |
| Branches inside bundles | A branch always ends a packet | Requires liveness information at the branch point |
| Safety checks for later passes | MakeCompressibleOpt, BranchRelaxation, ExpandPseudo, etc. can insert instructions between a hint and its members | Can be prevented with an in-compiler verifier pass |
| Packetizer cleanup | `hasMemoryBaseDefHazard` is overly conservative, and the ordering flags are coarse | Replace with a map of original order indices |
| Balancing unrolling and register pressure | Larger unrolling causes spills, and spills are serialized onto lane 0 | Current empirical optimum is 8. Needs a lane- and pressure-aware cost model |
| Wiring up YAML config | `StarbugVLIWConfig.cpp:192` TODO: the lane config YAML is not actually read | Small task; needed for lane-width sweeps |
| Strengthening validation | The 13 integer kernels were not run on the RTL, and there is no Spike lockstep or clang scalar baseline | Increases confidence in the evaluation. Can contribute without code changes |

### Unresolved Hardware Issues (the compiler must work around them)

- AUIPC, JAL, and branches inside a bundle use the hint's address as the PC.
- div/rem stalls in lanes 1–3 are not tracked in the local RTL.
- Whether a scalar NOP is needed between two consecutive bundles is unconfirmed. `forwarding_probe` tests exactly this.
- The benchmark `dp/Makefile` contains a warning about pointer-generation miscompilation (load\_access\_fault) under aggressive unrolling.

The recommended order is reproduction → strengthening validation (establishing baselines) → branch size model or cross-block bundling. The first two steps are needed for any improvement.
