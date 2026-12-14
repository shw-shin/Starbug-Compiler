#!/usr/bin/env bash
# knob_check.sh (plan 4.2, candidate 5): compile 4 constant-trip integer kernels with each
# Starbug unroll knob (team runner compile flags) and print the disassembly hash and the
# loop-unroll remarks (xN = partial factor N, fullN = fully unrolled N iterations).
# Usage: source scripts/env.sh; knob_check.sh OUTDIR
set -euo pipefail
: "${STARBUG_WS:?source scripts/env.sh first}"
O=$1; mkdir -p "$O"
K=$STARBUG_WS/compiler/starbug-llvm/bench/kernels
CC=("$STARBUG_LLVM/bin/clang" --target=riscv32-unknown-elf -march=rv32imac_zicsr -mabi=ilp32 -O3
    -mcmodel=medany -nostdlib -static -ffreestanding -fno-builtin
    -I "$STARBUG_WS/compiler/starbug-llvm/bench/common" -mcpu=starbug-vliw)
H="-mllvm -starbug-vliw-honor-unroll-factor=true"
for k in fir dot_product matmul bitops; do
  echo "== $k"
  for X in "" "-mllvm -starbug-vliw-unroll-factor=1" "-mllvm -starbug-vliw-unroll-factor=32" \
           "-mllvm -starbug-vliw-max-unroll=64" "-mllvm -starbug-vliw-force-unroll=false" \
           "-mllvm -starbug-vliw-partial-unroll-threshold=2000" "-mllvm -starbug-vliw-unroll-threshold=4000" \
           "-mllvm -unroll-count=4" \
           "$H -mllvm -starbug-vliw-unroll-factor=1" "$H -mllvm -starbug-vliw-unroll-factor=8"; do
    # shellcheck disable=SC2086
    "${CC[@]}" $X -Rpass=loop-unroll -c "$K/$k.c" -o "$O/t.o" 2> "$O/t.err"
    printf '  %-80s %s  %s\n' "${X:-default}" \
      "$(riscv64-unknown-elf-objdump -d "$O/t.o" | tail -n +3 | md5sum | cut -c1-8)" \
      "$(grep -o 'unrolled loop by a factor of [0-9]*\|completely unrolled loop with [0-9]* iterations' "$O/t.err" \
         | sed 's/unrolled loop by a factor of /x/;s/completely unrolled loop with /full/;s/ iterations//' | paste -sd' ')"
  done
done
