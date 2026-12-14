#!/usr/bin/env bash
# build_baseline.sh: the LLVM baseline fixed in 2.7/2.9 for all 10 benchmarks:
# the team's Makefile defaults + -mllvm -starbug-vliw-layout-predict-cond-branch=false
# (the setting that reproduces the team's V2 numbers). Same method as
# experiments/2026-11-28-llvm-diff/tools/build_layout_options.sh, all 10 benchmarks.
# Usage: source scripts/env.sh; build_baseline.sh  -> build/experiments/2026-11-28-coverage-ilp/predict_off/
set -euo pipefail
: "${STARBUG_WS:?source scripts/env.sh first}"
HERE="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
EXP="$(dirname "$HERE")"
OUT="$STARBUG_WS/build/experiments/2026-11-28-coverage-ilp/predict_off"
OD=riscv64-unknown-elf-objdump
# side_files() from 2.7 (objdump fallback + testbench side files + tohost check)
eval "$(sed -n '/^side_files() {/,/^}/p' "$STARBUG_WS/experiments/2026-11-28-llvm-diff/tools/build_variants.sh")"

rm -rf "$OUT"; mkdir -p "$OUT"
cp -r "$WALLY/examples/C/common" "$WALLY/examples/C/embench_starbug" "$OUT/"
cd "$OUT/embench_starbug"
rm -rf logs
make starbug-compile STARBUG_LLVM_BUILD="$STARBUG_LLVM" \
  EXTRA="-mllvm -starbug-vliw-layout-predict-cond-branch=false" > "$EXP/logs/build_predict_off.log" 2>&1
for e in */*_starbug.elf; do side_files "$e" 2>/dev/null; done   # objdump 2.44 aborts are handled inside
# static bundle check of the LLVM ELFs only (the top-level `verify` also rebuilds the hand-scheduled ones)
for b in */; do
  make -C "$b" verify-starbug BUNDLE_CHECK="$STARBUG_WS/compiler/starbug-llvm/tools/starbug_bundle_check.py"
done > "$EXP/logs/verify_predict_off.log" 2>&1 && echo "verify: all bundles legal" \
  || echo "verify: illegal bundles found (see logs/verify_predict_off.log)"
echo "predict_off: $(ls */*_starbug.elf | wc -l) ELFs"
sed -i "s#$HOME#~#g" "$EXP"/logs/*.log
