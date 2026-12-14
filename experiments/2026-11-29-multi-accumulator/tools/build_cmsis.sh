#!/usr/bin/env bash
# build_cmsis.sh (plan 4.2, candidate 6): the 10 CMSIS benchmarks with the new
# reference flags (LLVM baseline = team Makefile + predict off, + candidate-3 branch
# fixpoint, + candidate-2 scalar interleave 4), optionally with more interleaving of
# nested scalar reductions (more accumulators, -ffast-math).
# Usage: source scripts/env.sh; build_cmsis.sh VARIANT...
#   VARIANT: ref | rN (ref + -max-nested-scalar-reduction-interleave=N, upstream default 2)
#            | rN-sM (also raise -starbug-vliw-scalar-interleave to M; it caps the count)
#            any of these + _tCPU: add -mtune=CPU (borrowed scheduling model), e.g. r4_trocket
#            any of these + _laN: packetizer look-ahead N (team option, default 64), e.g. r4_la4
#   -> build/experiments/2026-11-29-multi-accumulator/cmsis/<variant>/
set -euo pipefail
: "${STARBUG_WS:?source scripts/env.sh first}"
HERE="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
EXP="$(dirname "$HERE")"
eval "$(sed -n '/^side_files() {/,/^}/p' "$STARBUG_WS/experiments/2026-11-28-llvm-diff/tools/build_variants.sh")"
OD=riscv64-unknown-elf-objdump
REF="-mllvm -starbug-vliw-layout-predict-cond-branch=false -mllvm -starbug-vliw-layout-branch-fixpoint=true -mllvm -starbug-vliw-scalar-interleave=4"
for v in "$@"; do
  w=$v; TUNE=""; LA=""
  [[ $v == *_la* ]] && { LA="-mllvm -starbug-vliw-packetizer-lookahead=${v#*_la}"; v=${v%%_la*}; }
  [[ $v == *_t* ]] && { TUNE="-mtune=${v#*_t}"; v=${v%%_t*}; }
  case $v in
    ref) X="$REF" ;;
    r*-s*) r=${v%-s*}; s=${v#*-s}; X="$REF -mllvm -max-nested-scalar-reduction-interleave=${r#r} -mllvm -starbug-vliw-scalar-interleave=$s" ;;
    r*)  X="$REF -mllvm -max-nested-scalar-reduction-interleave=${v#r}" ;;
    *) echo "unknown variant $v"; exit 2 ;;
  esac
  X="$X $TUNE $LA"; v=$w
  OUT="$STARBUG_WS/build/experiments/2026-11-29-multi-accumulator/cmsis/$v"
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
