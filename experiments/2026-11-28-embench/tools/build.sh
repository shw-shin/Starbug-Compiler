#!/usr/bin/env bash
# build.sh: build the embench_starbug CMSIS-DSP benchmarks three ways (plan 2.4).
#
# Copies hw/cvw/examples/C/{common,embench_starbug} to build/ (same relative layout, so the
# team's makefiles work unchanged and the cvw tree stays clean) and runs the top-level
# Makefile targets the team used (starbug-llvm docs/paper/07-reproduction.md §3):
#   scalar-wally   GCC -O3 rv32imafc_zicsr scalar
#   empty-wally    GCC, empty test_main (harness overhead)
#   vliw-wally     GCC + hand-scheduled VLIW assembly for the kernel
#   starbug-compile  Starbug LLVM (clang -O3 -mcpu=starbug-vliw + the makefile's -mllvm flags)
#   empty-starbug  LLVM, empty test_main
# then `make verify` (static bundle check of vliw-wally and starbug-compile ELFs) and the
# .memfile/.objdump.addr/.objdump.lab side files the testbench needs.
#
# Usage: source scripts/env.sh; build.sh     -> build/experiments/2026-11-28-embench/C/
set -euo pipefail
: "${STARBUG_WS:?source scripts/env.sh first}"
OUT="$STARBUG_WS/build/experiments/2026-11-28-embench"
EXP="$STARBUG_WS/experiments/2026-11-28-embench"
C="$OUT/C"
rm -rf "$OUT"; mkdir -p "$C" "$EXP/logs"; rm -f "$EXP/logs/objdump_fallback.log"
cp -r "$WALLY/examples/C/common" "$WALLY/examples/C/embench_starbug" "$C/"
cd "$C/embench_starbug"
rm -rf logs  # results of the team's own runs, if any were committed

T0=$SECONDS
make scalar-wally empty-wally vliw-wally starbug-compile empty-starbug \
  STARBUG_LLVM_BUILD="$STARBUG_LLVM" > "$EXP/logs/build.log" 2>&1
echo "build: $((SECONDS - T0)) s, $(ls */*.elf | wc -l) ELFs"

make verify BUNDLE_CHECK="$STARBUG_WS/compiler/starbug-llvm/tools/starbug_bundle_check.py" \
  > "$EXP/logs/verify.log" 2>&1 && echo "verify: all bundles legal" \
  || echo "verify: illegal bundles found (see logs/verify.log)"

# Side files. The testbench Makefile makes <elf>.objdump with `objdump -S -D`; GNU objdump
# 2.44 aborts when disassembling some float tables (.rodata.twiddleCoef_*). For those ELFs,
# write <elf>.objdump ourselves: code with -S -d, then each other section with -D -j,
# skipping only sections that crash. Labels such as tohost stay in the file.
OD=riscv64-unknown-elf-objdump
for e in */*.elf; do
  if ! $OD -S -D "$e" > "$e.objdump" 2>/dev/null; then
    $OD -S -d "$e" > "$e.objdump"
    skipped=""
    for sec in $($OD -h "$e" | awk '$2 ~ /^\./{print $2}'); do
      $OD -h -j "$sec" "$e" | grep -q CODE && continue
      if out=$($OD -D -j "$sec" "$e" 2>/dev/null); then
        printf '%s\n' "$out" | sed -n '/^Disassembly of section/,$p' >> "$e.objdump"
      else
        skipped+=" $sec"
      fi
    done
    echo "objdump fallback for $e: skipped$skipped" | tee -a "$EXP/logs/objdump_fallback.log"
  fi
  make -s -f "$WALLY/testbench/Makefile" "$e.memfile" "$e.objdump.addr" >/dev/null
  grep -qx "tohost" "$e.objdump.lab" || echo "WARNING: no tohost label for $e" >&2
done
sed -i "s#$HOME#~#g" "$EXP/logs/build.log" "$EXP/logs/verify.log"
