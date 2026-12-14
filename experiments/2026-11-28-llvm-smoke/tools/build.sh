#!/usr/bin/env bash
# build.sh: LLVM smoke test builds (plan 2.2).
#
# (a) starbug-llvm/starbug-tests/{dot_product,fir_filter,matmul}.c compiled to .s with the
#     flags of the team's compile_starbug.sh (our clang), to check that hints are emitted.
# (b) starbug_benchmarks dp / fir_filter / fft built with each Makefile's own
#     `starbug-compile` target (clang -O3 -mcpu=starbug-vliw + the Makefile's -mllvm flags,
#     GCC for syscalls.c and the link), in a COPY of the benchmark folder under build/.
#     The same objects are then relinked with the 1.7 wrapper (kernel_wrap.c) LAST, with
#     -Wl,--wrap=<kernel>, as <bench>_starbug_kw.elf and ..._kw_warm.elf. The kernel must
#     keep its offsets within 64 B lines (same address, or a shift by whole lines: clang
#     aligns the kernel .text to 64 B, so a longer unrelaxed call in main can push it one
#     line further, as for fir).
#
# Usage: source scripts/env.sh; build.sh      -> build/experiments/2026-11-28-llvm-smoke/
set -euo pipefail
HERE="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
: "${STARBUG_WS:?source scripts/env.sh first}"
OUT="$STARBUG_WS/build/experiments/2026-11-28-llvm-smoke"
COMMON="$WALLY/examples/C/common"
WRAP="$STARBUG_WS/experiments/2026-11-27-handsched-bench/tools/kernel_wrap.c"
GCC=riscv64-unknown-elf-gcc
rm -rf "$OUT"; mkdir -p "$OUT"

# ---- (a) starbug-tests ----
mkdir -p "$OUT/starbug-tests"
OUT_DIR="$OUT/starbug-tests" LLVM_BUILD="$STARBUG_LLVM" \
  bash "$STARBUG_WS/compiler/starbug-llvm/starbug-tests/compile_starbug.sh" >/dev/null
for s in "$OUT"/starbug-tests/*.s; do
  printf '(a) %-16s hints=%s\n' "$(basename "$s" .s)" "$(grep -c -E 'c\.li[[:space:]]+zero' "$s")"
done

# ---- (b) benchmarks via their Makefiles ----
# name | dir | kernel | KW macro | elf prefix | objects (= STARBUG_OBJS in that Makefile)
for line in "dp|dp|dot_product|KW_DP|dp|crt.starbug.o dp_main.starbug.o dp_scalar.starbug.o data.starbug.o syscalls.gcc.o" \
            "fir|fir_filter|fir_filter|KW_FIR|fir_test|crt.starbug.o fir_main.starbug.o fir_filter.starbug.o data.starbug.o syscalls.gcc.o" \
            "fft|fft|fft|KW_FFT|fft_test|crt.starbug.o fft_main.starbug.o fft.starbug.o data.starbug.o syscalls.gcc.o"; do
  IFS='|' read -r name dir kernel kw prefix objs <<<"$line"
  d="$OUT/$name"
  cp -r "$WALLY/examples/C/starbug_benchmarks/$dir" "$d"
  ( cd "$d"
    make -s starbug-compile COMMON_DIR="$COMMON" STARBUG_LLVM_BUILD="$STARBUG_LLVM" > make.log 2>&1 \
      || { cat make.log; exit 1; }
    for o in $objs; do [[ -f $o ]] || { echo "missing $o after make" >&2; exit 1; }; done
    lf=(-march=rv32imac_zicsr -mabi=ilp32 -mcmodel=medany -nostdlib -static -T"$COMMON/test.ld" -I"$COMMON"
        --sysroot="$("$GCC" -print-sysroot)")
    for warm in "" "_warm"; do
      def=(-D"$kw"); [[ -n $warm ]] && def+=(-DKW_WARM)
      "$GCC" -O2 -march=rv32imac_zicsr -mabi=ilp32 -mcmodel=medany -nostdlib "${def[@]}" -c "$WRAP" -o "kw$warm.o"
      # shellcheck disable=SC2086
      "$GCC" "${lf[@]}" -Wl,--wrap="$kernel" $objs "kw$warm.o" -lgcc -o "${prefix}_starbug_kw$warm.elf"
    done
    a1=$(riscv64-unknown-elf-nm "${prefix}_starbug.elf" | awk -v s="$kernel" '$3==s{print $1}')
    a2=$(riscv64-unknown-elf-nm "${prefix}_starbug_kw.elf" | awk -v s="$kernel" '$3==s{print $1}')
    riscv64-unknown-elf-objdump -d "${prefix}_starbug_kw.elf" > "${prefix}_starbug_kw.elf.dis"
    printf '(b) %-4s objs: %s\n    kernel %s plain=%s wrapped=%s %s  hints=%s\n' "$name" "$objs" "$kernel" "$a1" "$a2" \
      "$(d=$(( 0x$a2 - 0x$a1 )); if (( d == 0 )); then echo same; elif (( d % 64 == 0 )); then echo "shifted by $d bytes (whole 64 B lines: line offsets unchanged)"; else echo "DIFFERENT line offsets"; fi)" \
      "$(grep -c -E 'c\.li[[:space:]]+zero' "${prefix}_starbug_kw.elf.dis")" )
done
