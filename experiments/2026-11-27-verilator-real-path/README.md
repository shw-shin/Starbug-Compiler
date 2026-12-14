# 2026-11-27: Verilator rerun via the real path (plan 1.4–1.6)

English | [한국어](README.ko.md)

Goal: check that the Verilator fix committed in 1.3 works in the workspace `hw/cvw`, not just in a scratch copy, and run the FP bundle probe (`fp_vliw_probe`) for the first time.

## Conditions

| Item | Value |
| --- | --- |
| cvw | `hw/cvw` branch `starbug-verilator`, commit `db201dcc6` (= `lock-base` + Verilator fix) |
| Environment | `source scripts/env.sh` (`NONPROF="--stats -Wno-fatal"`) |
| Toolchain | GCC 14.2.0, Spike 1.1.1-dev, Verilator 5.036 |
| `forwarding_probe` | ELF built on 2026-11-25, unchanged (`-march=rv32gc`). sha256 `8e0587cdb103793b…` (same as the earlier experiment) |
| `fp_vliw_probe` | `make` in `hw/cvw/examples/C/fp_vliw_probe` (`-march=rv32imafc_zicsr -mabi=ilp32 -O0`). sha256 `09f7e23fee3bd81d…` |

Before running, removed the empty build directory `sim/verilator/wkdir/rv32gc_forwarding_probe_forwarding_probe.elf/` (4 KB) left by the failed 2026-11-25 run.

## Results

| # | What | Result | Simulated / wall time | Log |
| --- | --- | --- | --- | --- |
| 0 | Environment check | cvw `db201dcc6` `starbug-verilator` | | `logs/00_env.txt` |
| 1 | `wsim rv32gc --elf forwarding_probe.elf --sim verilator` (plan 1.4) | **0/36 failed** | 11 µs / run 10.0 s, 36.8 s with build | `logs/01_wsim_rv32gc.log` |
| 2 | `wsim starbug --elf forwarding_probe.elf --sim verilator` (plan 1.5) | **0/36 failed** | 11 µs / run 16.7 s, 46.1 s with build | `logs/02_wsim_starbug.log` |
| 3 | Build `fp_vliw_probe` | OK (text 11910 B) | | `logs/03_build_fp_vliw_probe.log` |
| 4 | `spike --isa=rv32imafc_zicsr fp_vliw_probe.elf` | **0/38 failed** | | `logs/04_spike_fp_vliw_probe.log` |
| 5 | `wsim starbug --elf fp_vliw_probe.elf --sim verilator` (plan 1.6) | **0/38 failed** | 15 µs / run 22.3 s, 32.1 s with build | `logs/05_wsim_starbug_fp.log` |
| 6 | `wsim rv32gc --elf fp_vliw_probe.elf --sim verilator` (scalar control) | **0/38 failed** | 15 µs / run 13.7 s, 22.9 s with build | `logs/06_wsim_rv32gc_fp.log` |

- Every Verilator build shows the same 10 lint warnings as on 2026-11-25 (`PINMISSING` ×7, `WIDTHEXPAND` ×2, `WIDTHTRUNC` ×1); with `-Wno-fatal` they stay warnings. No other warnings or errors.
- Builds are faster than before (74 s), probably thanks to ccache (not measured).
- The linker warning `requires executable stack` comes from the `.S` file lacking `.note.GNU-stack`; it does not affect bare-metal runs.
- Home paths in the logs were replaced with `~`.

## Interpretation and limits

- The 1.3 fix gives the same results via the real path as in the scratch copy. Verilator simulation now works from the workspace cvw.
- Both probes compare against the result of executing the bundle's instructions in order. So **passing does not show that bundles were actually issued in parallel**: they would also pass if the hardware rejected the bundles and ran them sequentially. Parallel issue must be checked separately with `mcycle` (plan 2.6) or waveforms/traces (ties in with plan 1.9).
- Simulated time is printed only in µs, so rv32gc and starbug look the same. Both probes are dominated by `printf`, so they are poor for cycle comparisons anyway.

## Next

- Plan 1.7: run the `starbug_benchmarks` hand-scheduled benchmarks (`*-wally` targets) on RTL.
- Plan 1.9: check that bundles really issue in parallel, and whether a NOP is needed between consecutive bundles (cycles or trace).
- `hw/cvw/sim/verilator/wkdir` is 956 MB (~230 MB per ELF). Once benchmarks start, a cleanup approach is needed.

## Reproduce

```bash
source scripts/env.sh
E=experiments/2026-11-27-verilator-real-path
C=hw/cvw/examples/C
make -C $C/forwarding_probe
make -C $C/fp_vliw_probe
wsim rv32gc --elf $C/forwarding_probe/forwarding_probe.elf --sim verilator     # 1
wsim starbug --elf $C/forwarding_probe/forwarding_probe.elf --sim verilator    # 2
spike --isa=rv32imafc_zicsr $C/fp_vliw_probe/fp_vliw_probe.elf                 # 4
wsim starbug --elf $C/fp_vliw_probe/fp_vliw_probe.elf --sim verilator          # 5
wsim rv32gc --elf $C/fp_vliw_probe/fp_vliw_probe.elf --sim verilator           # 6
grep -h "summary:" $E/logs/0[1-6]_*.log                                        # expected results
```

Needs `hw/cvw` on branch `starbug-verilator` (made by `scripts/apply_patches.sh`). Each `wsim` builds its own Verilator model (~230 MB in `hw/cvw/sim/verilator/wkdir`).
Compare the `summary: N/36 failed` and `N/38 failed` lines with the committed `$E/logs/`.
