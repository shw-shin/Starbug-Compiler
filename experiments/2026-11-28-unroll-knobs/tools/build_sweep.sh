#!/usr/bin/env bash
# build_sweep.sh (plan 4.2, candidate 5): the team's 13 integer kernels with the team
# runner (run_bench.py --skip-sim), new reference flags (branch fixpoint + scalar
# interleave 4), for each unroll factor, with -starbug-vliw-honor-unroll-factor on
# (variant uN) or the reference alone (variant ref).
# Usage: source scripts/env.sh; build_sweep.sh VARIANT...   (ref | uN, e.g. u1 u8)
#   -> build/experiments/2026-11-28-unroll-knobs/team/build_<variant>/starbug/*.elf
set -euo pipefail
: "${STARBUG_WS:?source scripts/env.sh first}"
T="$STARBUG_WS/build/experiments/2026-11-28-unroll-knobs/team"
if [[ ! -d $T/bench ]]; then
  mkdir -p "$T"; cp -r "$STARBUG_WS/compiler/starbug-llvm/bench" "$STARBUG_WS/compiler/starbug-llvm/tools" "$T/"
  rm -rf "$T/bench/build"
fi
REF="-starbug-vliw-layout-branch-fixpoint=true -starbug-vliw-scalar-interleave=4"
cd "$T/bench"
for v in "$@"; do
  case $v in
    ref) F="$REF" ;;
    u*)  F="$REF -starbug-vliw-force-unroll=true -starbug-vliw-honor-unroll-factor=true -starbug-vliw-unroll-factor=${v#u}" ;;
    *) echo "unknown variant $v"; exit 2 ;;
  esac
  rm -rf build "../build_$v"
  STARBUG_CC="$STARBUG_LLVM/bin/clang" python3 run_bench.py --skip-sim --backend-flags="$F" \
    --out "../results_$v.json" > "../build_$v.log" 2>&1
  mv build "../build_$v"
  echo "$v: $(ls ../build_$v/starbug/*.elf | wc -l) ELFs"
done
