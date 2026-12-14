#!/usr/bin/env bash
# build_unroll.sh: the team's 03-compiler §6 claim "the measured knee is 8 (max 16)" (plan 3.1 (c)).
# All 10 benchmarks on our LLVM baseline (team Makefile defaults + predict off), with
#   -mllvm -starbug-vliw-unroll-factor=F -mllvm -starbug-vliw-max-unroll=M
# for (F,M) = (4,8) (16,32) (64,512, the old setting). (8,16) is the default = the 2.9 baseline
# build, reused as is. The knobs apply only to loops with a constant trip count, simple CFG and
# no calls (RISCVTargetTransformInfo.cpp), and the team Makefile sets force-unroll=false.
# Usage: source scripts/env.sh; build_unroll.sh  -> build/experiments/2026-11-28-claims-audit/unroll_F_M/
set -euo pipefail
: "${STARBUG_WS:?source scripts/env.sh first}"
HERE="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
EXP="$(dirname "$HERE")"
OD=riscv64-unknown-elf-objdump
eval "$(sed -n '/^side_files() {/,/^}/p' "$STARBUG_WS/experiments/2026-11-28-llvm-diff/tools/build_variants.sh")"
PRED='-mllvm -starbug-vliw-layout-predict-cond-branch=false'
for fm in 4_8 16_32 64_512; do
  F=${fm%_*}; M=${fm#*_}
  d="$STARBUG_WS/build/experiments/2026-11-28-claims-audit/unroll_$fm"
  rm -rf "$d"; mkdir -p "$d"
  cp -r "$WALLY/examples/C/common" "$WALLY/examples/C/embench_starbug" "$d/"
  cd "$d/embench_starbug"
  make starbug-compile STARBUG_LLVM_BUILD="$STARBUG_LLVM" \
    EXTRA="$PRED -mllvm -starbug-vliw-unroll-factor=$F -mllvm -starbug-vliw-max-unroll=$M" \
    > "$EXP/logs/build_unroll_$fm.log" 2>&1
  for e in */*_starbug.elf; do side_files "$e" 2>/dev/null; done
  for b in */; do
    make -C "$b" verify-starbug BUNDLE_CHECK="$STARBUG_WS/compiler/starbug-llvm/tools/starbug_bundle_check.py"
  done > "$EXP/logs/verify_unroll_$fm.log" 2>&1 && v="all bundles legal" || v="ILLEGAL bundles (see log)"
  echo "unroll_$fm: $(ls */*_starbug.elf | wc -l) ELFs, verify: $v"
  cd - >/dev/null
done
sed -i "s#$HOME#~#g" "$EXP"/logs/*unroll*.log
