#!/usr/bin/env bash
# build_final.sh (plan 4.3): build every ELF of the final phase-4 reference with the
# current build/llvm (compiler/llvm-project branch starbug-phase4):
#   cmsis  : the 10 CMSIS benchmarks, team Makefile targets          (EXTRA = -mllvm flags)
#   int    : the team's 13 integer kernels, team run_bench.py --skip-sim (--backend-flags)
#   alias  : the candidate-2 overlap test (experiments/2026-11-28-alias-versioning/alias_test)
#   off    : regression builds with all phase-4 options off (phase 2 baseline flags for
#            CMSIS, runner defaults for the integer kernels)
# Final reference = LLVM baseline (team Makefile + predict off) + branch fixpoint
# (candidate 3) + scalar interleave 4 (candidate 2) + packetizer look-ahead 4 (candidate 6).
# Usage: source scripts/env.sh; build_final.sh [cmsis] [int] [alias] [off]
#   -> build/experiments/2026-11-29-phase4-verify/{cmsis,int,alias,off_cmsis,off_int}/
set -euo pipefail
: "${STARBUG_WS:?source scripts/env.sh first}"
HERE="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
EXP="$(dirname "$HERE")"
eval "$(sed -n '/^side_files() {/,/^}/p' "$STARBUG_WS/experiments/2026-11-28-llvm-diff/tools/build_variants.sh")"
OD=riscv64-unknown-elf-objdump
B="$STARBUG_WS/build/experiments/2026-11-29-phase4-verify"
CHECK="$STARBUG_WS/compiler/starbug-llvm/tools/starbug_bundle_check.py"
PHASE4="-starbug-vliw-layout-branch-fixpoint=true -starbug-vliw-scalar-interleave=4 -starbug-vliw-packetizer-lookahead=4"
mllvm() { local o=""; for f in "$@"; do o="$o -mllvm $f"; done; echo "$o"; }
BASE_CMSIS="$(mllvm -starbug-vliw-layout-predict-cond-branch=false)"

cmsis() {  # $1 = out dir, $2 = EXTRA
  local OUT=$1 X=$2
  rm -rf "$OUT"; mkdir -p "$OUT/logs"
  cp -r "$WALLY/examples/C/common" "$WALLY/examples/C/embench_starbug" "$OUT/"
  ( cd "$OUT/embench_starbug"; rm -rf logs
    for b in */; do
      b=${b%/}; [[ -f $b/Makefile ]] || continue
      make -C "$b" starbug-compile STARBUG_LLVM_BUILD="$STARBUG_LLVM" EXTRA="$X" > "$OUT/logs/$b.log" 2>&1
    done
    for e in */*_starbug.elf; do side_files "$e" 2>/dev/null || true; done
    for b in */; do
      [[ -f $b/Makefile ]] || continue
      make -C "$b" verify-starbug BUNDLE_CHECK="$CHECK" || true
    done > "$OUT/verify.log" 2>&1 )
  echo "$(basename "$OUT"): $(ls "$OUT"/embench_starbug/*/*_starbug.elf | wc -l) ELFs, $(grep -c 'UNSAFE bundles *: 0' "$OUT/verify.log") with 0 unsafe"
}
intk() {  # $1 = out dir, $2 = backend flags (runner adds -mllvm)
  local OUT=$1 F=$2
  rm -rf "$OUT"; mkdir -p "$OUT"
  cp -r "$STARBUG_WS/compiler/starbug-llvm/bench" "$STARBUG_WS/compiler/starbug-llvm/tools" "$OUT/"
  rm -rf "$OUT/bench/build"
  ( cd "$OUT/bench" && STARBUG_CC="$STARBUG_LLVM/bin/clang" python3 run_bench.py --skip-sim \
      ${F:+--backend-flags="$F"} --out "$OUT/results.json" > "$OUT/build.log" 2>&1 )
  local n=0
  for e in "$OUT"/bench/build/starbug/*.elf; do
    python3 "$CHECK" "$e" 2>&1 | grep -q 'UNSAFE bundles *: 0' && n=$((n+1))
  done
  echo "$(basename "$OUT"): $(ls "$OUT"/bench/build/starbug/*.elf | wc -l) starbug ELFs, $n with 0 unsafe"
}
for what in "${@:-cmsis int alias off}"; do for w in $what; do case $w in
  cmsis) cmsis "$B/cmsis" "$BASE_CMSIS $(mllvm $PHASE4)" ;;
  int)   intk "$B/int" "$PHASE4" ;;
  alias)
    OUT="$B/alias"; rm -rf "$OUT"; mkdir -p "$OUT/embench_starbug"
    cp -r "$WALLY/examples/C/common" "$OUT/"; cp -r "$WALLY/examples/C/embench_starbug/common" "$OUT/embench_starbug/"
    cp -r "$STARBUG_WS/experiments/2026-11-28-alias-versioning/alias_test" "$OUT/embench_starbug/"
    make -C "$OUT/embench_starbug/alias_test" starbug-compile STARBUG_LLVM_BUILD="$STARBUG_LLVM" \
      EXTRA="$BASE_CMSIS $(mllvm $PHASE4)" > "$OUT/build.log" 2>&1
    make -C "$OUT/embench_starbug/alias_test" verify-starbug BUNDLE_CHECK="$CHECK" > "$OUT/verify.log" 2>&1 || true
    ( cd "$OUT/embench_starbug/alias_test" && side_files alias_test_starbug.elf 2>/dev/null || true )
    echo "alias: $(grep 'UNSAFE' "$OUT/verify.log" | tr -s ' ')" ;;
  off)
    cmsis "$B/off_cmsis" "$BASE_CMSIS"
    intk "$B/off_int" "" ;;
  *) echo "unknown $w"; exit 2 ;;
esac; done; done
