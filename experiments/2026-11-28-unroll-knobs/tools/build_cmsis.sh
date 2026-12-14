#!/usr/bin/env bash
# build_cmsis.sh (plan 4.2, candidate 5): the 10 CMSIS benchmarks with the new
# reference flags (LLVM baseline = team Makefile + predict off, + candidate-3 branch
# fixpoint, + candidate-2 scalar interleave 4), optionally with an honoured unroll factor.
# Usage: source scripts/env.sh; build_cmsis.sh VARIANT...
#   VARIANT: ref (new reference: + scalar interleave 4) | uN (ref + forced, honoured
#            unroll factor N; the Makefile's -starbug-vliw-force-unroll=false is overridden)
#   -> build/experiments/2026-11-28-unroll-knobs/cmsis/<variant>/
set -euo pipefail
: "${STARBUG_WS:?source scripts/env.sh first}"
HERE="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
EXP="$(dirname "$HERE")"
eval "$(sed -n '/^side_files() {/,/^}/p' "$STARBUG_WS/experiments/2026-11-28-llvm-diff/tools/build_variants.sh")"
OD=riscv64-unknown-elf-objdump
REF="-mllvm -starbug-vliw-layout-predict-cond-branch=false -mllvm -starbug-vliw-layout-branch-fixpoint=true -mllvm -starbug-vliw-scalar-interleave=4"
for v in "$@"; do
  case $v in
    ref) X="$REF" ;;
    u*)  X="$REF -mllvm -starbug-vliw-force-unroll=true -mllvm -starbug-vliw-honor-unroll-factor=true -mllvm -starbug-vliw-unroll-factor=${v#u}" ;;
    *) echo "unknown variant $v"; exit 2 ;;
  esac
  OUT="$STARBUG_WS/build/experiments/2026-11-28-unroll-knobs/cmsis/$v"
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
