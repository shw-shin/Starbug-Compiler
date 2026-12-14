#!/usr/bin/env bash
# build_clang_scalar.sh (plan 3.5; team 08-open-questions §1.2): the 10 CMSIS-DSP benchmarks
# built with the same Makefile target (starbug-compile) and flags as the LLVM baseline, but
# for a plain RV32 CPU: STARBUG_CPU=generic-rv32 (no Starbug feature, so no packetizer and no
# layout pass) and no Starbug -mllvm options. Same clang, same -O3/-ffast-math/-march.
# Usage: source scripts/env.sh; build_clang_scalar.sh -> build/experiments/2026-11-28-validation-gaps/clang_scalar/
set -euo pipefail
: "${STARBUG_WS:?source scripts/env.sh first}"
HERE="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
EXP="$(dirname "$HERE")"
OUT="$STARBUG_WS/build/experiments/2026-11-28-validation-gaps/clang_scalar"
OD=riscv64-unknown-elf-objdump
eval "$(sed -n '/^side_files() {/,/^}/p' "$STARBUG_WS/experiments/2026-11-28-llvm-diff/tools/build_variants.sh")"
rm -rf "$OUT"; mkdir -p "$OUT"
cp -r "$WALLY/examples/C/common" "$WALLY/examples/C/embench_starbug" "$OUT/"
cd "$OUT/embench_starbug"
make starbug-compile STARBUG_LLVM_BUILD="$STARBUG_LLVM" STARBUG_CPU=generic-rv32 STARBUG_MLLVM= \
  > "$EXP/logs/build_clang_scalar.log" 2>&1
for e in */*_starbug.elf; do side_files "$e" 2>/dev/null; done
n=$(ls */*_starbug.elf | wc -l)
hints=$(for e in */*_starbug.elf; do $OD -d "$e" | grep -c "c.li	zero,[1-4]$" || true; done | paste -sd+ | bc)
echo "clang_scalar: $n ELFs, hints in all ELFs: $hints"
sed -i "s#$HOME#~#g" "$EXP"/logs/build_clang_scalar.log
