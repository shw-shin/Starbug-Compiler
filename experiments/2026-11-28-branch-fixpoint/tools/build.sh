#!/usr/bin/env bash
# build.sh (plan 4.2, candidate 3): the 10 CMSIS benchmarks with the LLVM baseline flags
# (team Makefile + predict off, 2.9), fixed-point branch sizing off and on, each with the
# layout pass's verbose offset dump (one log per benchmark, for check_offsets.py).
# Usage: source scripts/env.sh; build.sh VARIANT...   (VARIANT: off | fix)
#   -> build/experiments/2026-11-28-branch-fixpoint/<variant>/
set -euo pipefail
: "${STARBUG_WS:?source scripts/env.sh first}"
HERE="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
EXP="$(dirname "$HERE")"
eval "$(sed -n '/^side_files() {/,/^}/p' "$STARBUG_WS/experiments/2026-11-28-llvm-diff/tools/build_variants.sh")"
OD=riscv64-unknown-elf-objdump
BASE="-mllvm -starbug-vliw-layout-predict-cond-branch=false -mllvm -starbug-vliw-bundle-layout-verbose=1"
for v in "$@"; do
  case $v in
    off) X="$BASE" ;;
    fix) X="$BASE -mllvm -starbug-vliw-layout-branch-fixpoint=true" ;;
    *) echo "unknown variant $v"; exit 2 ;;
  esac
  OUT="$STARBUG_WS/build/experiments/2026-11-28-branch-fixpoint/$v"
  rm -rf "$OUT"; mkdir -p "$OUT/logs"
  cp -r "$WALLY/examples/C/common" "$WALLY/examples/C/embench_starbug" "$OUT/"
  cd "$OUT/embench_starbug"; rm -rf logs
  for b in */; do
    b=${b%/}; [[ -f $b/Makefile ]] || continue
    make -C "$b" starbug-compile STARBUG_LLVM_BUILD="$STARBUG_LLVM" EXTRA="$X" > "$OUT/logs/$b.log" 2>&1
  done
  for e in */*_starbug.elf; do side_files "$e" 2>/dev/null || true; done
  rc=0
  for b in */; do
    [[ -f $b/Makefile ]] || continue
    make -C "$b" verify-starbug BUNDLE_CHECK="$STARBUG_WS/compiler/starbug-llvm/tools/starbug_bundle_check.py" || rc=1
  done > "$EXP/logs/verify_$v.log" 2>&1
  echo "$v: $(ls */*_starbug.elf | wc -l) ELFs, verify rc=$rc"
done
