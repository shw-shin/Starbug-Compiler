# 2026-11-27: Cross-check on server Questa (plan 1.10)

English | [한국어](README.ko.md)

Status: **done (2026-11-28)**. Both acceptance criteria met: original (A) = fixed (B) = local Verilator, down to cycles.

## Results

Server <rice-server> (RHEL8), Questa Sim-64 2023.2, 2026-11-27 23:08–23:38 (44 runs). The original result tarball is in `incoming/` (not in git; contains server paths); a copy with paths replaced by `<pkg>`, `<server-home>` is in `questa/results/`. Comparison: `python3 tools/compare.py questa/results verilator-baseline` → `compare.txt`.

| Comparison | Result |
| --- | --- |
| Result lines (probe cases and summary, `bundle_gap_probe` cycles per iteration, KWRAP `mcycle`/`minstret`/checksum) | all 21 runs A = B = V |
| End time | A = B (to the ns). V's printed us = round(A / 10⁶) in all 21 runs, consistent with the untimescaled testbench being read as ns by Questa and ps by Verilator |
| Debug D lines (`forwarding_probe`) | 87 lines, A = B = V |
| Questa compile | 0 errors for A and B. A has one extra warning: `cache.sv(79): Port 'ReadDataLine' already declared in this scope (vlog-2248)`. Unconnected `PCSrcE`/`IEUAdrE` warnings on lanes 1–3 (vopt-2718) appear for both (the same as Verilator's `PINMISSING`) |

**Conclusion**: the Verilator fix does not change behavior. The phase 1 Verilator numbers hold on Questa as well. The duplicate declaration Verilator rejects as an error is only a warning in Questa.

**Problem during the run**: the first full run was started twice; the two runs deleted each other's `wkdir` and failed (`compile FAILED`, `rc=12`). They were stopped and the run restarted. The results used come from the single run started at 23:08; all log file times were checked to fall within it (the start of `summary.txt` still holds lines from the earlier runs, so the summary of record is `incoming/run.out`). `run_questa.sh` now takes a lock and checks for earlier results.

## Purpose

All phase 1 RTL results come from Verilator, and two RTL files were changed to make Verilator work (`notes/phase1-verilator-report.md` 4.2). The team used only Questa. This experiment checks two things:

1. **The fix does not change behavior**: the original (A) and the fixed version (B) give the same results in Questa.
2. **Verilator matches Questa**: for the same ELFs, local Verilator (B) results equal the Questa results.

## Approach

Claude cannot access the server (plan 0.8). So:

1. Build a package for the server locally (`tools/make_package.sh` → `build/questa-xcheck/starbug-xcheck-<date>.tar.gz`).
2. The user runs it on the server (steps in `pkg/README_SERVER.md`, `README.md` inside the package).
3. The results go into `incoming/` and are compared with the Verilator baseline (`verilator-baseline/`).

### Package design

| Item | Contents | Why |
| --- | --- | --- |
| Two RTLs | A = `lock-base` (`a3daf96b4`), B = `starbug-verilator` (`db201dcc6`), tracked files only via `git archive`. They differ only in `cache.sv` and `rvvitbwrapper.sv` (checked by the script) | question 1 |
| Only part of cvw | `src/`, `testbench/`, `config/`, `sim/questa/`, `bin/extractFunctionRadix.sh`, `addins/verilog-ethernet/{rtl,lib}` (2.7 MB): what `wally.do` compiles | Full cvw is 2.3 GB; ethernet `example/` has symlink loops, so it is left out |
| 18 ELFs | 3 probes + 15 hand-scheduled benchmark runs (9 cold, 6 warm), with `.memfile`, `.objdump.addr`, `.objdump.lab` pre-generated | At run time the testbench calls `$system("make -f $WALLY/testbench/Makefile …")` to make these files. With them pre-built, `make` does nothing, so the server needs no RISC-V tools (checked with a PATH without them) |
| bash instead of `wsim` | `run_questa.sh` calls `vsim` directly | The server has Python 3.6.8; whether `wsim` runs on it cannot be checked |
| Compile once per config | `compile.do`: compile only, with the same `vlog`/`vopt` options as `wally.do`; then one `vsim -lib … testbenchopt +ElfFile=…` per ELF | `wally.do` deletes and recompiles the library on every run (36 times) |
| End of run | `onbreak {resume}; onerror {quit -f}; run -all; quit -f` | Under Questa the testbench ends with `$stop` (`` `ifdef QUESTA ``); same pattern as `wally.do` |
| Debug run | `forwarding_probe` + `+STARBUG_VLIW_DEBUG`; full log gzipped, `STARBUGDBG D` lines kept separately | Compare bundles accepted in Decode with Verilator |

The script flow was tested with a stub `vsim`: 4 compiles + 44 runs each get one line in `summary.txt`, and the result tarball is created.

### Verilator baseline

`tools/run_verilator_baseline.sh` runs **the same ELF files** from the package on local Verilator (`hw/cvw` `starbug-verilator` = B), with the same list and log format. The 1.7 ELFs were rebuilt when warm mode was added, so comparisons use this baseline. The model is built once per config and reused via `+ElfFile` (first use of the approach noted in plan 2.5).

## Acceptance criteria (set before seeing results)

| Comparison | Must be equal | If not |
| --- | --- | --- |
| A vs B (both Questa) | Every run's result line (`summary: N/M failed`, `KWRAP … cycles=… checksum=…`) **exactly**; debug D lines too | The fix changed behavior; revisit phase 1 results |
| B Questa vs B Verilator | Pass/fail and checksums must match. Cycles (`mcycle`) are expected to match too (same RTL, both cycle-accurate) | Locate the difference; could be 4-state (X) handling or initialization. If cycles differ, report Questa values alongside the phase 1 numbers |

## Files

| Path | Contents |
| --- | --- |
| `pkg/` | Files that go into the package: `compile.do`, `run_questa.sh`, `check_env.sh`, `README_SERVER(.ko).md` |
| `tools/make_package.sh` | Builds the package |
| `tools/run_verilator_baseline.sh` | Verilator baseline |
| `verilator-baseline/` | Baseline results (same format) |
| `incoming/` | Where the server results go (to come) |

## Server facts (from the user)

- Python 3.6.8 → the package uses no Python.
- Server <rice-server> (RHEL8): `vsim` and `vlog` are in `/clear/apps/elec8/bin`, on the default PATH. `vsim -version` = Questa Sim-64 2023.2 (2023.04). `vopt` is not on PATH, but `compile.do` uses it only as a command inside `vsim`, so it should work (step 3's test run confirms). The team scripts' `/rs23/shared/questa/...` does not exist on <rice-server>; `module` has no questa.

## Reproduce

```bash
source scripts/env.sh
E=experiments/2026-11-27-questa-crosscheck
make -C hw/cvw/examples/C/forwarding_probe
make -C hw/cvw/examples/C/fp_vliw_probe
make -C experiments/2026-11-27-bundle-issue/bundle_gap_probe
experiments/2026-11-27-handsched-bench/tools/build.sh
$E/tools/make_package.sh            # -> build/questa-xcheck/starbug-xcheck-<date>.tar.gz
$E/tools/run_verilator_baseline.sh  # rewrites $E/verilator-baseline/
# on the server: steps 1-5 of $E/pkg/README_SERVER.md; bring results-*.tar.gz back to $E/incoming/ (not in git)
# tar xzf $E/incoming/results-*.tar.gz -C $E/incoming    # then use $E/incoming/results below
python3 $E/tools/compare.py $E/questa/results $E/verilator-baseline
```

Needs `hw/cvw` on branch `starbug-verilator` (the baseline script checks this) and the tag `lock-base` (both from `scripts/clone_all.sh` and `scripts/apply_patches.sh`); the package holds both RTL variants.
The Questa part needs a Questa install with a license on a server; the package scripts and the server README are in `pkg/`. Without Questa, the last line still runs on the committed `questa/results/`.
Compare the new `verilator-baseline/` with the committed one (`git diff --stat $E/verilator-baseline`) and the `compare.py` output with `compare.txt`.
