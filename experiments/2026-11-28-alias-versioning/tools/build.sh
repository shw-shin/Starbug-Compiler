#!/usr/bin/env bash
# build.sh (plan 4.2, candidate 2): the 10 CMSIS benchmarks with the
# reference flags (LLVM baseline = team Makefile + predict off, plus the candidate-3
# fixed-point branch sizing) and scalar interleaving in the loop vectorizer.
# Usage: source scripts/env.sh; build.sh VARIANT...
#   VARIANT: ref | ilN (scalar interleave N, forced: -starbug-vliw-scalar-interleave=N
#            -force-vector-interleave=N) | iaN (scalar interleave up to N, cost model decides)
#            suffix -na: add -fno-associative-math (no FP reassociation, so reductions are
#            not split into several accumulators; isolates the alias-check effect)
#   -> build/experiments/2026-11-28-alias-versioning/<variant>/
set -euo pipefail
: "${STARBUG_WS:?source scripts/env.sh first}"
HERE="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
EXP="$(dirname "$HERE")"
eval "$(sed -n '/^side_files() {/,/^}/p' "$STARBUG_WS/experiments/2026-11-28-llvm-diff/tools/build_variants.sh")"
OD=riscv64-unknown-elf-objdump
REF="-mllvm -starbug-vliw-layout-predict-cond-branch=false -mllvm -starbug-vliw-layout-branch-fixpoint=true"
for v in "$@"; do
  NA=""; w=$v
  [[ $v == *-na ]] && { NA="-fno-associative-math"; v=${v%-na}; }
  case $v in
    ref) X="$REF" ;;
    il*) X="$REF -mllvm -starbug-vliw-scalar-interleave=${v#il} -mllvm -force-vector-interleave=${v#il}" ;;
    ia*) X="$REF -mllvm -starbug-vliw-scalar-interleave=${v#ia}" ;;
    *) echo "unknown variant $v"; exit 2 ;;
  esac
  X="$X $NA"; v=$w
  OUT="$STARBUG_WS/build/experiments/2026-11-28-alias-versioning/$v"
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
