# 2026-12-13: Issue-slot use of the final build (for the final report, VII-C)

English | [한국어](README.ko.md)

Goal: the proposal lists bundle utilization as an evaluation metric, but only the LLVM baseline (2.9) and hand-scheduled code had been profiled. This adds the final phase-4 build (baseline + branch fixpoint + scalar interleave 4 + look-ahead 4). Measurement only; no compiler change, no new build (user decision 2026-12-13).

## Method

- `tools/profile_final.sh`: the team's `starbug_profile.py` (Spike PC histogram joined with the static bundle map) and `starbug_straddle.py` (execution-weighted line crossing) on the 10 final CMSIS ELFs from 4.3 (`build/experiments/2026-11-29-phase4-verify/cmsis`). Same tools and options as 2.9 `profile_all.sh`. 1 s.
- `tools/compare.py` → [`results.md`](results.md): dominant function (the team's choice, as in 2.9), hand and baseline from the 2.9 profiles, final from here.
- Definitions (team, 02-results §4): ILP = payload / issue cycles (bundle = 1 cycle, hint not counted); coverage = % of payload inside bundles; effective ILP counts line-crossing (declined) bundles as scalar, as the RTL runs them (2.9 D2).
- Tool version check: `compiler/starbug-llvm` is on `starbug-phase4` (candidate-4 checker rule). Re-profiling the 2.9 ELFs with it gives identical results for all 10 LLVM baseline ELFs (profile and straddle); 6 hand-scheduled ELFs differ slightly (bundles with lane-0 branches are parsed differently under the new rule). Hand numbers are therefore taken from 2.9 (pinned tools, 40/40 = team).

## Result

| | hand ILP → effective | baseline effective | final effective | final coverage |
| --- | ---: | ---: | ---: | ---: |
| geomean (5) | 1.513 → 1.400 | 1.490 | **1.518** | 54.7% (baseline 55.7%) |
| geomean (10) | 1.632 → 1.481 | 1.467 | **1.496** | 52.4% (baseline 53.3%) |

- Issue-slot use barely changes (+1.9% on 5) while RTL cycles fall 12% (team-method geomean 1.402 → 1.596). The phase-4 gains come from **fewer stalls**, not from fuller bundles. Spike issue slots do not model latency (2.9 limit), so they cannot show this.
- Per kernel: lms_n128 1.268 → 1.384, fir_n128 1.352 → 1.479 (effective) rise; rfft512 2.036 → 1.800 and rfft2048 2.042 → 1.973 fall while their cycles fall slightly (23,775 → 23,713; 89,155 → 85,159). Which option lowers the rfft ILP was not separated.
- The final build has no declined bundles in the dominant functions except dct4 (effective = ILP elsewhere); the baseline lost some in fir and lms (branch fixpoint, candidate 3).
- The hand-scheduled lead in raw ILP (1.632 on 10) shrinks to 1.481 once its declined bundles are counted.

## Files

- `tools/profile_final.sh`, `profiles/final/` (text + JSON), `tools/compare.py`, `results.md`

## Reproduce

**Run first**: `2026-11-29-phase4-verify` (final CMSIS ELFs in `cmsis/`, from its `tools/build_final.sh`).

```bash
source scripts/env.sh
E=experiments/2026-12-13-final-utilization
$E/tools/profile_final.sh
mkdir -p build/experiments/2026-12-13-final-utilization
python3 $E/tools/compare.py > build/experiments/2026-12-13-final-utilization/results.md
```

Needs the final CMSIS ELFs in `build/experiments/2026-11-29-phase4-verify/cmsis` (see that README's Reproduce, `tools/build_final.sh`). Run with `compiler/starbug-llvm` on `starbug-phase4`, as the committed profiles were.

`profile_final.sh` rewrites `profiles/final/` in place (`git diff`); compare `results.md` with the committed one. `compare.py` takes the hand and baseline profiles from the committed `experiments/2026-11-28-coverage-ilp/profiles/`; if you regenerate those, the hand profiles must come from the pinned checker tools (`compiler/starbug-llvm` at `lock-base`), see Method.
