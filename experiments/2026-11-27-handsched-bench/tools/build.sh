#!/usr/bin/env bash
# Build the starbug_benchmarks *-wally ELFs (scalar / vliw / empty) out of tree.
#
# Uses the same gcc command as the benchmark Makefiles' *-wally targets
# (-O2 rv32gc, common/crt.S + test.ld), with two differences:
#   - outputs go to $OUT/<bench>/ (the cvw submodule stays clean)
#   - "<v>_kw" also links tools/kernel_wrap.c LAST, with -Wl,--wrap=<kernel>,
#     so mcycle is measured around each kernel call; earlier code addresses do not move.
#   - "<v>_kw_warm" is the same with -DKW_WARM (first call runs once unmeasured, warm I-cache)
# Plain ELFs (no wrapper) are built too, to check that the kernel addresses match.
#
# Usage: source scripts/env.sh; build.sh [OUT]
set -euo pipefail
HERE="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
: "${WALLY:?source scripts/env.sh first}"
OUT="${1:-$STARBUG_WS/build/experiments/2026-11-27-handsched-bench}"
BENCH="$WALLY/examples/C/starbug_benchmarks"
COMMON="$WALLY/examples/C/common"
CC=riscv64-unknown-elf-gcc
CFLAGS=(-O2 -gdwarf-2 -march=rv32gc -mabi=ilp32 -mcmodel=medany -nostdlib -static
        -fno-tree-loop-distribute-patterns -T"$COMMON/test.ld" -I"$COMMON")

# bench | dir | driver | data | kernel | KW macro | scalar src | vliw src | empty src | elf prefix
# (sources taken from each Makefile's SCALAR_SRC / VLIW_SRC / EMPTY_SRC)
BENCHES=(
  "dp|dp|dp_main.c|data.S|dot_product|KW_DP|dp_scalar.c|dp_vliw_basic.S|dp_empty.c|dp"
  "fir|fir_filter|fir_main.c|data.S|fir_filter|KW_FIR|fir_filter_scalar.c|fir_filter_vliw_unrolled.S|fir_filter_empty.c|fir_test"
  "fft|fft|fft_main.c|data.S|fft|KW_FFT|fft_scalar.c|fft_vliw_cordic.S|fft_empty.c|fft_test"
)

for line in "${BENCHES[@]}"; do
  IFS='|' read -r name dir driver data kernel kw ssrc vsrc esrc prefix <<<"$line"
  src="$BENCH/$dir"
  od="$OUT/$name"
  mkdir -p "$od"
  for v in scalar vliw empty; do
    case $v in scalar) k=$ssrc;; vliw) k=$vsrc;; empty) k=$esrc;; esac
    plain="$od/${prefix}_${v}_wally.elf"
    wrapped="$od/${prefix}_${v}_wally_kw.elf"
    warm="$od/${prefix}_${v}_wally_kw_warm.elf"
    ( cd "$src"
      "$CC" "${CFLAGS[@]}" "$COMMON/crt.S" "$driver" "$k" "$data" "$COMMON/syscalls.c" \
        -lgcc -o "$plain"
      "$CC" "${CFLAGS[@]}" -D"$kw" -Wl,--wrap="$kernel" "$COMMON/crt.S" "$driver" "$k" "$data" \
        "$COMMON/syscalls.c" "$HERE/kernel_wrap.c" -lgcc -o "$wrapped"
      "$CC" "${CFLAGS[@]}" -D"$kw" -DKW_WARM -Wl,--wrap="$kernel" "$COMMON/crt.S" "$driver" "$k" \
        "$data" "$COMMON/syscalls.c" "$HERE/kernel_wrap.c" -lgcc -o "$warm" )
    # kernel address must be the same with and without the wrapper
    a1=$(riscv64-unknown-elf-nm "$plain" | awk -v s="$kernel" '$3==s{print $1}')
    a2=$(riscv64-unknown-elf-nm "$wrapped" | awk -v s="$kernel" '$3==s{print $1}')
    printf '%-4s %-6s kernel %-12s plain=%s wrapped=%s %s\n' "$name" "$v" "$kernel" "$a1" "$a2" \
      "$([[ $a1 == "$a2" ]] && echo same || echo DIFFERENT)"
    riscv64-unknown-elf-objdump -d "$wrapped" > "$wrapped.dis"
  done
done
