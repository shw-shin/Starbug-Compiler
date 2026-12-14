# 2026-11-28: Bundle checker rejects branches, jumps and `auipc` in any lane (plan 4.2, candidate 4)

English | [한국어](README.ko.md)

Phase 3.4 showed that every lane of an accepted bundle sees the hint's address as PC, so `auipc`, jumps and taken branches are wrong in lane 0 too (`experiments/2026-11-28-hw-constraints/`). The team contract and checker allowed them in lane 0. This candidate fixes the tooling; it changes no binary.

## Change (`compiler/starbug-llvm`, local branch `starbug-phase4`, commit `13f545f`; backup `patches/starbug-llvm/0001-…patch`)

| File | Change |
| --- | --- |
| `tools/starbug_isa.py` | new class set `PC_SENSITIVE = {branch, jump, pcrel}` and `Insn.is_pc_sensitive` (compressed forms included: `c.j`, `c.jal`, `c.jr`, `c.jalr`, `c.beqz`, `c.bnez`) |
| `tools/starbug_bundle_check.py` | lane 0: error if the member is PC-sensitive. Lanes 1–3 unchanged (already errors) |
| `tools/test/bundles.S`, `run_tests.sh` | cases 9 (`auipc` lane 0), 10 (`beq` lane 0), 11 (`jal ra` lane 0); expected unsafe 5 → 8 |
| `docs/HARDWARE_CONTRACT.md` | §3 table note and new §3.2 with the probe results; rule "no branch, jump or `auipc` in any lane". Traps inside a bundle (`mepc`) noted as untested |

## Verification

1. **Self-test** (on a copy, because it writes `bundles.o` next to itself): 10/10 pass, 8 unsafe. The pinned checker on the same `bundles.o` reports 5, so cases 9–11 are new detections.
2. **Real ELFs** (`tools/compare_rules.py`, `logs/compare_rules.txt`): for every ELF, unsafe(new) must equal unsafe(old) ∪ the 3.4 scan (bundles with a branch/jump/`auipc` member in any lane).

| ELFs | count | unsafe old | unsafe new | scan | mismatches |
| --- | ---: | ---: | ---: | ---: | ---: |
| Hand-scheduled CMSIS (2.4/2.6) | 10 | 6 | 36 | 32 | 0 |
| LLVM baseline CMSIS (2.9) | 10 | 0 | 0 | 0 | 0 |
| LLVM integer kernels (3.5) | 13 | 0 | 0 | 0 | 0 |
| Hand-scheduled integer kernels (1.7) | 9 | 0 | 0 | 0 | 0 |

Newly flagged hand-scheduled bundles per ELF: fir 6, dct4 8 (its 9th, a lane-1 `beqz`, was already flagged), biquad 1; lms and rfft 0, exactly the 3.4 scan. dct4's other old error is a RAW hazard in `arm_bitreversal_16`, as in rfft. The compiler output is unaffected (0 everywhere), since the packetizer treats these instructions as barriers (3.2).

No RTL runs: the checker does not change any binary, so cycles and SNR are those of 2.9 / 3.5.

## Consequence

With this branch checked out, `make verify` with `BUNDLE_CHECK` now fails for the hand-scheduled fir and biquad binaries (dct4 already failed). This is intended: they pass on RTL only by coincidence of layout (3.4). To reproduce phase 2 exactly, use the pinned checker (`git -C compiler/starbug-llvm switch --detach 5b35333`).

## Reproduce

```bash
source scripts/env.sh
S=$(mktemp -d); cp -r compiler/starbug-llvm/tools $S/ && bash $S/tools/test/run_tests.sh
mkdir -p $S/old; for f in starbug_bundle_check.py starbug_isa.py; do git -C compiler/starbug-llvm show 5b35333:tools/$f > $S/old/$f; done
E=experiments/2026-11-28-checker-pc-rule; B=build/experiments   # ELFs from embench, coverage-ilp, validation-gaps, handsched-bench
{ echo "# hand-scheduled CMSIS (2.4/2.6)"; python3 $E/tools/compare_rules.py $S/old $B/2026-11-28-embench/C/embench_starbug/*/*_vliw_wally.elf
  echo "# LLVM baseline CMSIS (2.9: layout on, predict off)"; python3 $E/tools/compare_rules.py $S/old $B/2026-11-28-coverage-ilp/predict_off/embench_starbug/*/*_starbug.elf
  echo "# LLVM integer kernels (3.5)"; python3 $E/tools/compare_rules.py $S/old $B/2026-11-28-validation-gaps/team/bench/build/starbug/*.elf
  echo "# hand-scheduled integer kernels (1.7)"; python3 $E/tools/compare_rules.py $S/old $(ls $B/2026-11-27-handsched-bench/*/*vliw*.elf)
} > $E/logs/compare_rules.txt 2>&1
```
