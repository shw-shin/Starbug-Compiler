# 2026-11-25: environment validation (Spike, Verilator rv32gc / starbug)

English | [한국어](README.ko.md)

Goal: check that the freshly installed toolchain can build an ELF and run it on Spike and on the Starbug RTL in Verilator, before going further in phase 1.

## Setup

| Item | Value |
| --- | --- |
| cvw | `rvru/cvw@lm/fp` `a3daf96b` (= `lock-base`, unmodified) |
| Toolchain | `~/riscv`: GCC 14.2.0, Spike 1.1.1-dev, Verilator 5.036 (`source scripts/env.sh`) |
| Program | `hw/cvw/examples/C/forwarding_probe` built with its own Makefile (`-march=rv32gc -mabi=ilp32 -O0`); ELF sha256 `8e0587cdb103793b…` |
| Machine | WSL2, 20 cores, 31 GB RAM |

The probe runs 36 cases (Starbug bundles and their scalar equivalents) and prints `summary: N/36 failed`. On a non-Starbug core the hint `c.li x0, N` is a NOP, so all cases must pass everywhere.

## Results

| # | What | Result | Log |
| --- | --- | --- | --- |
| 0 | `spike --isa=rv32gc forwarding_probe.elf` | **0/36 failed** | `logs/00_spike_rv32gc.log` |
| 1 | `wsim rv32gc --elf … --sim verilator` (cvw unmodified) | **Verilator build fails** (7 errors, see below) | `logs/01_wsim_rv32gc_unpatched.log` |
| 2 | scratch copy + fixes 1, 2 | build stops: 10 lint warnings are fatal | `logs/02_build_rv32gc_fix12.log` |
| 3 | same, `make OPT="--assert -Wno-fatal"` | wrong method: `OPT` is passed on to the generated C++ make and g++ rejects `--assert` | `logs/03_build_rv32gc_fix12_OPT_wrong.log` |
| 4 | same, `make NONPROF="--stats -Wno-fatal"` | build OK, 74 s, 575 MB | `logs/04_build_rv32gc_fix12_wnofatal.log` |
| 5 | run `rv32gc` model | **0/36 failed**, $finish at 11 µs, 11 s wall | `logs/05_run_rv32gc.log` |
| 6 | build `starbug` config (same fixes) | build OK | `logs/06_build_starbug.log` |
| 7 | run `starbug` model | **0/36 failed**, $finish at 11 µs, 17 s wall | `logs/07_run_starbug.log` |

Runs 2–7 used a throwaway copy of `src/ testbench/ config/ sim/verilator/ bin/ addins/verilog-ethernet` in the session scratch dir (`WALLY` pointed at the copy); paths in those logs are replaced by `<scratch-cvw-copy>`. The workspace cvw tree was not changed.

The run time of this probe is dominated by `printf`, so rv32gc vs starbug cycles are **not** meaningful here; compare cycles with the benchmarks later.

## Why Verilator fails on the unmodified fork

The Starbug team ran only Questa, which tolerates these. All three come from Starbug commits, not from upstream cvw.

1. `src/cache/cache.sv:79`: `ReadDataLine` is an output port (line 49) and is declared again as an internal `logic` → "Duplicate declaration". Fix: drop it from line 79. (Added in `78c66588e`, 2026-01-24.)
2. `testbench/common/rvvitbwrapper.sv:90-100`: still points at `dut.core.ieu.dp.regf` and `dut.core.fpu.fpu.fregfile`. Starbug moved the register files to `dut.core.regfile_widened` and `dut.core.fregfile_widened` (`wallypipelinedcore.sv:921,934`). The wrapper sits in a disabled generate branch (`RVVI_SYNTH_SUPPORTED=0`), but Verilator resolves hierarchical names in all branches. Fix: point at lane 0 of the widened files (`a3/we3/wd3`, `wa_0/we0/wd_0`).
3. Lint warnings that Verilator treats as fatal: 7× `PINMISSING` (lanes 1–3 `ieu` instances leave `PCSrcE`, `IEUAdrE` open; `lsu` leaves cache `ReadDataLine` open), 3× `WIDTHEXPAND/WIDTHTRUNC` in `uncore/ram_ahb.sv:45`, `rom_ahb.sv:43`. Behaviour-neutral. Workaround: add `-Wno-fatal` (warnings stay in the log). `sim/verilator/Makefile` has `NONPROF?=--stats`, so it can come from the environment without editing the Makefile.

Fixes 1 and 2 as a patch (not applied yet): [`cvw-verilator-fix.candidate.patch`](cvw-verilator-fix.candidate.patch) (`git apply --check` passes on `lock-base`).

## Notes

- `wsim … --sim verilator` builds a separate model per ELF name (`sim/verilator/wkdir/<config>_<elf>`), so each new ELF costs ~1 min of build.
- `examples/C/embench_starbug/run_questa_vliw.py` hardcodes `--sim questa`; Verilator runs of the benchmarks need another runner or a flag.
- The failed run 1 left `hw/cvw/sim/verilator/wkdir/rv32gc_forwarding_probe_forwarding_probe.elf/` (build output, ignored by git).

## Next

2026-11-27: steps 1 and 2 done (cvw `starbug-verilator` commit `db201dcc6`, `patches/cvw/`, `env.sh`). Step 3 is tracked as 1.4–1.6 in `notes/plan.md`.

1. In `hw/cvw`: `git switch -c starbug-verilator lock-base`, apply the patch, commit; copy it to `patches/`.
2. `scripts/env.sh`: `export NONPROF="--stats -Wno-fatal"`.
3. Rerun through the real path: `wsim rv32gc` and `wsim starbug` with `--sim verilator` on `forwarding_probe`, then `fp_vliw_probe`.

## Reproduce

```bash
source scripts/env.sh
E=experiments/2026-11-25-env-validation
P=$PWD/hw/cvw/examples/C/forwarding_probe/forwarding_probe.elf
git -C hw/cvw switch --detach lock-base
make -C hw/cvw/examples/C/forwarding_probe
spike --isa=rv32gc $P                                                     # run 0
NONPROF=--stats wsim rv32gc --elf $P --sim verilator                      # run 1: build fails
git -C hw/cvw apply $PWD/$E/cvw-verilator-fix.candidate.patch             # fixes 1, 2
NONPROF=--stats make -C hw/cvw/sim/verilator WALLYCONF=rv32gc TEST=probe PLUS_ARGS=+ElfFile=$P   # run 2: lint warnings fatal
make -C hw/cvw/sim/verilator WALLYCONF=rv32gc TEST=probe PLUS_ARGS=+ElfFile=$P                   # runs 4, 5 (env.sh sets NONPROF="--stats -Wno-fatal")
make -C hw/cvw/sim/verilator WALLYCONF=starbug TEST=probe PLUS_ARGS=+ElfFile=$P                  # runs 6, 7
git -C hw/cvw checkout -- src testbench && git -C hw/cvw switch starbug-verilator
```

This experiment ran on the unmodified cvw (`lock-base`), before the Verilator fix was committed; the steps above check it out and apply the fix by hand, then return to the patched branch. The original runs 2–7 used a scratch copy of cvw and were not scripted, so the `make` lines are a reconstruction (same Makefile, same `NONPROF`); run 3 (the wrong `OPT=` method) is left out. Rerun on 2026-12-13: runs 0, 1, 2, 4–7 give the committed errors, warnings and results.
Compare the `summary: N/36 failed` lines and the Verilator errors/warnings with `$E/logs/`.
