#!/usr/bin/env bash
# build.sh (plan 4.2, candidate 1, no-code trial): the 10 CMSIS benchmarks with the
# reference flags (LLVM baseline = team Makefile + predict off, plus the candidate-3
# fixed-point branch sizing) and another CPU's scheduling model via -mtune.
# Usage: source scripts/env.sh; build.sh VARIANT...
#   VARIANT: ref | noalias (packetizer may move loads above stores: team option, unsafe
#            in general) | noalias-trace (also the team's pre-RA trace scheduler) |
#            any -mtune value (rocket, sifive-7-series, andes-45-series, generic-ooo)
#   -> build/experiments/2026-11-28-latency-sched/<variant>/
set -euo pipefail
: "${STARBUG_WS:?source scripts/env.sh first}"
HERE="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
EXP="$(dirname "$HERE")"
eval "$(sed -n '/^side_files() {/,/^}/p' "$STARBUG_WS/experiments/2026-11-28-llvm-diff/tools/build_variants.sh")"
OD=riscv64-unknown-elf-objdump
REF="-mllvm -starbug-vliw-layout-predict-cond-branch=false -mllvm -starbug-vliw-layout-branch-fixpoint=true"
for v in "$@"; do
  case $v in
    ref) X="$REF" ;;
    noalias) X="$REF -mllvm -starbug-vliw-assume-no-memory-alias=true" ;;
    noalias-trace) X="$REF -mllvm -starbug-vliw-assume-no-memory-alias=true -mllvm -starbug-vliw-enable-trace-scheduler=true" ;;
    *)   X="$REF -mtune=$v" ;;
  esac
  OUT="$STARBUG_WS/build/experiments/2026-11-28-latency-sched/$v"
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
