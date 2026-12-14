#!/usr/bin/env bash
# profile_all.sh: execution-weighted bundle profile (starbug_profile.py) and straddle rate
# (starbug_straddle.py) for every benchmark under 4 builds (plan 2.9). Spike runs the hint as
# a NOP, so a PC histogram joined with the static bundle map gives issue slots per run.
#   hand      hand-scheduled ELF (*_vliw_wally.elf, 2.4 build)
#   v1        LLVM, layout pass off (2.7 layout_off = team V1 10/10)
#   default   LLVM, pinned-commit default (layout on, predict on; 2.4 build)
#   baseline  LLVM, layout on, predict off (= team V2; the baseline fixed in 2.9)
# Output: profiles/<build>/<bench>.{profile.txt,profile.json,straddle.txt,straddle.json}
# Usage: source scripts/env.sh; profile_all.sh
set -euo pipefail
: "${STARBUG_WS:?source scripts/env.sh first}"
HERE="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
EXP="$(dirname "$HERE")"
T="$STARBUG_WS/compiler/starbug-llvm/tools"
B="$STARBUG_WS/build/experiments"
declare -A DIR=(
  [hand]="$B/2026-11-28-embench/C/embench_starbug"
  [v1]="$B/2026-11-28-llvm-diff/layout_off/embench_starbug"
  [default]="$B/2026-11-28-embench/C/embench_starbug"
  [baseline]="$B/2026-11-28-coverage-ilp/predict_off/embench_starbug"
)
for build in hand v1 default baseline; do
  o="$EXP/profiles/$build"; mkdir -p "$o"
  suffix=starbug; [[ $build == hand ]] && suffix=vliw_wally
  for d in "${DIR[$build]}"/*/; do
    [[ -f $d/Makefile ]] || continue
    b=$(basename "$d"); e="$d/${b}_${suffix}.elf"
    python3 "$T/starbug_profile.py" --top 8 --json "$o/$b.profile.json" "$e" > "$o/$b.profile.txt"
    python3 "$T/starbug_straddle.py" --top 8 --json "$o/$b.straddle.json" "$e" > "$o/$b.straddle.txt"
  done
  echo "$build: $(ls "$o"/*.profile.json | wc -l) benchmarks"
done
# relative paths only in committed files
sed -i "s#$STARBUG_WS/##g; s#$HOME#~#g" "$EXP"/profiles/*/*
