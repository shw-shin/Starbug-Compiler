# Reproducing and Improving LLVM Code Generation for STARBUG

English | [한국어](README.ko.md)

ELEC 554 (Rice University) project. STARBUG is a RISC-V core, built on CORE-V Wally, that issues up to four instructions together when a compressed HINT `c.li x0, N` marks them as a bundle. This repository reproduces the STARBUG team's hardware and LLVM compiler from their public sources, analyzes where the compiled code loses cycles, and improves the compiler.

Final report: [`notes/final-report/`](notes/final-report/) (LaTeX, IEEE format; `make` builds `main.pdf`; Korean companion `report.ko.md`).

## Results in brief

All cycle counts are RTL simulation (Verilator 5.036), cross-checked in Questa Sim-64 2023.2.

| | Geomean speedup, 5 headline CMSIS-DSP programs | All 10 |
| --- | ---: | ---: |
| LLVM baseline (team's published numbers, reproduced exactly) | 1.402 | 1.366 |
| Team's hand-scheduled code | 1.465 | 1.404 |
| **This work: final build** | **1.596** | **1.585** |
| Upper bound (a): same instructions, ideal schedule | 2.460 | 2.304 |

- The team's published cycle tables reproduce exactly from the pinned sources, once one misdocumented option (`-starbug-vliw-layout-predict-cond-branch=false`) is set.
- Every lane of a bundle sees the hint's address as PC, so branches, jumps and `auipc` are unsafe in any lane; the bundle checker now rejects them.
- The main loss was scheduling restricted by possible aliasing before register allocation. Three opt-in compiler options fix most of it: a branch-size fixpoint in the layout pass, scalar interleaving with LLVM's run-time alias checks, and a packetizer look-ahead of 4.
- With all new options off, the compiler output is byte-identical to the pinned compiler. All final programs give the same results on RTL, Spike and Questa.

Speedup = GCC scalar cycles on the `rv32gc` core / cycles on the `starbug` core (the team's method). Details, other baselines and limits: the final report, [`notes/phase4-summary.md`](notes/phase4-summary.md), [`notes/limits-and-alternatives.md`](notes/limits-and-alternatives.md).

## Layout

| Path | Contents |
| --- | --- |
| `notes/final-report/` | Final report (LaTeX source, figures, Korean companion) |
| `notes/` | Plan with per-task status (`plan.md`), phase summaries, claim audit, compiler structure, limits and alternatives; `report/` = overview of phases 1–4 with figures |
| `experiments/<date>-<topic>/` | One folder per experiment: README (question, method, results, rerun commands), tools, logs and result tables |
| `patches/` | All changes to the external repositories, as `git format-patch` files |
| `scripts/` | Clone, patch, toolchain, LLVM build, environment, benchmark runner |
| `repos.lock` | Pinned URL / branch / commit of each external repository |
| `docs/collected/` | Description of public STARBUG documents used (PDFs not redistributed) |

Not in this repository (created by the scripts): `hw/cvw/`, `compiler/llvm-project/`, `compiler/starbug-llvm/`, `docs/starbug-fp-docs/` (clones), `build/` (LLVM build, ELFs, simulation logs).

## Reproduce

Tested on Ubuntu 22.04 (WSL2), 20 cores, 47 GB RAM. Disk: about 10 GB for the clones and 5 GB for builds, plus the toolchain.

1. **System packages** (needs sudo):
   ```
   sudo apt install autoconf automake autotools-dev bison flex texinfo gperf libtool patchutils help2man perl-doc \
     ccache numactl mold gtkwave libmpc-dev libmpfr-dev libgmp-dev libslirp-dev device-tree-compiler \
     libboost-regex-dev libboost-system-dev libfl2 libfl-dev libunwind-dev libgoogle-perftools-dev \
     ninja-build poppler-utils cmake
   ```
   Also install [uv](https://docs.astral.sh/uv/). For the report: `texlive-latex-recommended texlive-latex-extra texlive-publishers texlive-fonts-recommended texlive-pictures latexmk`.
2. **Clone the pinned sources** (full history; each pinned commit is tagged `lock-base`):
   ```
   scripts/clone_all.sh
   ```
3. **Apply this project's changes** (creates branch `starbug-verilator` in cvw and `starbug-phase4` in llvm-project and starbug-llvm):
   ```
   scripts/apply_patches.sh --check   # optional: check only
   scripts/apply_patches.sh
   scripts/make_starbug_scalar.sh     # core configuration used by the integer-kernel flow
   ```
4. **Toolchain** into `~/riscv` (GCC 14.2.0, Spike, Verilator 5.036, elf2hex, Python 3.11 venv; about 1 hour):
   ```
   scripts/install_toolchain.sh
   ```
5. **Build the LLVM fork** into `build/llvm` (clang + RISC-V; about 25 minutes at `-j8`):
   ```
   scripts/build_llvm.sh
   ```
6. **Environment** (in every shell; without it, other RISC-V tools on `PATH` may be picked up):
   ```
   source scripts/env.sh
   ```
7. **Run an experiment**: each `experiments/<date>-<topic>/README.md` lists its commands under "Reproduce". Benchmarks run on Verilator through `scripts/run_bench.sh` (one model per core configuration, reused for every ELF). Simulation is deterministic, so cycle counts should match the logs exactly.
   Most experiments stand alone. Five read another experiment's outputs under `build/experiments/`, so run that one first (each README says so under "Reproduce"):
   - `2026-11-28-branch-fixpoint`, `2026-11-28-validation-gaps` → `2026-11-28-alias-versioning` → `2026-11-29-multi-accumulator`
   - `2026-11-28-embench`, `2026-11-28-coverage-ilp` → `2026-11-28-kernel-bottlenecks`, `2026-11-28-hw-constraints`
   - `2026-11-29-phase4-verify` → `2026-12-13-final-utilization`
8. **Questa cross-check** (optional, needs Questa): the `questa-pkg/` (or `pkg/`) folders in `experiments/2026-11-27-questa-crosscheck`, `2026-11-28-embench` and `2026-11-29-phase4-verify` contain the server-side scripts and instructions.

Compiler options of the final build (all new ones default off), added to the team Makefile's `clang` flags:
```
-mllvm -starbug-vliw-layout-predict-cond-branch=false   # LLVM baseline (the team's published setting)
-mllvm -starbug-vliw-layout-branch-fixpoint=true        # change B
-mllvm -starbug-vliw-scalar-interleave=4                # change C
-mllvm -starbug-vliw-packetizer-lookahead=4             # change D (existing option)
```

## Sources

- Hardware: [rvru/cvw](https://github.com/rvru/cvw), branch `lm/fp` (CORE-V Wally with STARBUG)
- Compiler: [leomarek/llvm-project](https://github.com/leomarek/llvm-project), branch `codex/starbug-vliw`, and [leomarek/starbug-llvm](https://github.com/leomarek/starbug-llvm) (workspace, bundle checker, benchmark flows)
- Team reports: [leomarek/starbug-fp-docs](https://github.com/leomarek/starbug-fp-docs)

Exact commits: [`repos.lock`](repos.lock).

## License

The scripts, tools and documents written for this project are under the [MIT License](LICENSE). The files in `patches/` modify third-party code and fall under the license of the repository they apply to (LLVM: Apache 2.0 with LLVM exceptions; CVW and starbug-llvm: see those repositories). Log files contain the output of the respective tools.

## Documentation language

Documents exist in English (`*.md`) and Korean (`*.ko.md`). Script comments and output are in English.
