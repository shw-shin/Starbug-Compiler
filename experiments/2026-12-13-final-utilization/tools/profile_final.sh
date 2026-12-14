#!/usr/bin/env bash
# profile_final.sh: Spike issue-slot profile and line-crossing report of the final phase-4
# CMSIS build, with the same team tools and options as plan 2.9 (coverage-ilp/tools/profile_all.sh).
# Input: build/experiments/2026-11-29-phase4-verify/cmsis (final ELFs, 4.3)
# Output: profiles/final/<bench>.{profile,straddle}.{txt,json}
# Usage: source scripts/env.sh; tools/profile_final.sh
set -euo pipefail
: "${STARBUG_WS:?source scripts/env.sh first}"
HERE="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
EXP="$(dirname "$HERE")"
T="$STARBUG_WS/compiler/starbug-llvm/tools"
D="$STARBUG_WS/build/experiments/2026-11-29-phase4-verify/cmsis/embench_starbug"
o="$EXP/profiles/final"; mkdir -p "$o"
for d in "$D"/*/; do
  [[ -f $d/Makefile ]] || continue
  b=$(basename "$d"); e="$d/${b}_starbug.elf"
  [[ -f $e ]] || continue
  python3 "$T/starbug_profile.py" --top 8 --json "$o/$b.profile.json" "$e" > "$o/$b.profile.txt"
  python3 "$T/starbug_straddle.py" --top 8 --json "$o/$b.straddle.json" "$e" > "$o/$b.straddle.txt"
done
echo "final: $(ls "$o"/*.profile.json | wc -l) benchmarks"
sed -i "s#$STARBUG_WS/##g; s#$HOME#~#g" "$o"/*
