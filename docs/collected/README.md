# Starbug Documents Gathered by Hand

English | [한국어](README.ko.md)

Public STARBUG documents that are not in any GitHub repository and were used as background. The PDFs are not redistributed here; they are listed so that the claims taken from them can be traced. The team-report repository (`docs/starbug-fp-docs/`, created by `scripts/clone_all.sh`) is pinned in `repos.lock`.

| Document (original file) | Contents | Original file name / notes |
| --- | --- | --- |
| `RISCV-Summit-EU-2026_pretalx.pdf` | pretalx page of the RISC-V Summit Europe 2026 poster talk "STARBUG: RISC-V Hint Instructions for Lightweight VLIW Execution on Embedded DSP Workloads" (2026-06-11, Poster Island C, Leo Marek). Abstract: HINT-encoded static bundles, MPACT prototype, 4-wide integer VLIW on CVW, verified in Questa/Verilator, FPGA; FFT/FIR/IIR/dot-product kernels. 2 pages | `STARBUG_ RISC-V Hint Instructions for Lightweight VLIW Execution on Embedded DSP Workloads __ RISC-V Summit Europe 2026 __ pretalx.pdf` |
| `Starbug_RISC-V_Europ_ND00HNc.pdf` | The poster for that talk ("STARBUG - Hybrid VLIW"; linked from the pretalx page as "Poster"). Problems of traditional VLIW, `c.li x0, N` bundle marker, execution model. 1 page | Unchanged |
| `STARBUG_Abstract_CASS.pdf` | 2-page extended abstract "Exploiting RISC-V Hint Instructions for Lightweight VLIW Execution" (Marek, Chekler, Chen, Chae, Carr, Simar; 2026-01). MPACT evaluation, CVW RTL, hand-written DSP benchmarks (FFT, IIR, FIR, dot product) | Also on the first author's website |

Descriptions checked against the PDF contents (2026-11-25).
