#!/usr/bin/env bash
# build_int.sh (plan 4.2, candidate 6): the team's 13 integer kernels with the team runner
# (run_bench.py --skip-sim) and the new reference flags (branch fixpoint + scalar
# interleave 4), plus: rN (nested scalar reduction interleave N), laN (packetizer
# look-ahead N), combined with '_' (e.g. r4_la4); 'ref' = reference alone.
# Usage: source scripts/env.sh; build_int.sh VARIANT...
#   -> build/experiments/2026-11-29-multi-accumulator/team/build_<variant>/starbug/*.elf
set -euo pipefail
: "${STARBUG_WS:?source scripts/env.sh first}"
T="$STARBUG_WS/build/experiments/2026-11-29-multi-accumulator/team"
if [[ ! -d $T/bench ]]; then
  mkdir -p "$T"; cp -r "$STARBUG_WS/compiler/starbug-llvm/bench" "$STARBUG_WS/compiler/starbug-llvm/tools" "$T/"
  rm -rf "$T/bench/build"
fi
cd "$T/bench"
for v in "$@"; do
  F="-starbug-vliw-layout-branch-fixpoint=true -starbug-vliw-scalar-interleave=4"
  for p in ${v//_/ }; do
    case $p in
      ref) ;;
      r*)  F="$F -max-nested-scalar-reduction-interleave=${p#r}" ;;
      la*) F="$F -starbug-vliw-packetizer-lookahead=${p#la}" ;;
      *) echo "unknown part $p"; exit 2 ;;
    esac
  done
  rm -rf build "../build_$v"
  STARBUG_CC="$STARBUG_LLVM/bin/clang" python3 run_bench.py --skip-sim --backend-flags="$F" \
    --out "../results_$v.json" > "../build_$v.log" 2>&1
  mv build "../build_$v"
  echo "$v: $(ls ../build_$v/starbug/*.elf | wc -l) ELFs"
done
