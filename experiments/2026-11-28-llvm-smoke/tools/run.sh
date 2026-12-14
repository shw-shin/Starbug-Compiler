#!/usr/bin/env bash
# run.sh: run the LLVM smoke-test ELFs (plan 2.2, 2.3).
#   - Spike (rv32gc): output checksum must match the 1.7 scalar/hand-scheduled builds
#   - starbug_bundle_check.py (2.3): static bundle safety + line straddles
#   - starbug Verilator: mcycle via the wrapper (cold, warm) and a +STARBUG_VLIW_DEBUG run
#     for bundle acceptance (bundle_trace.py --func). One model per config, reused.
# Usage: source scripts/env.sh; run.sh   (after build.sh)
set -u
HERE="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
EXP="$(dirname "$HERE")"
B="$STARBUG_WS/build/experiments/2026-11-28-llvm-smoke"
LOG="$EXP/logs"; mkdir -p "$LOG"
CHECK="$STARBUG_WS/compiler/starbug-llvm/tools/starbug_bundle_check.py"
TRACE="$STARBUG_WS/experiments/2026-11-27-bundle-issue/tools/bundle_trace.py"
VDIR="$WALLY/sim/verilator"
MODEL="$VDIR/wkdir/starbug_xcheck/Vtestbench"
[[ -x $MODEL ]] || make -C "$VDIR" WALLYCONF=starbug TEST=xcheck "$MODEL" > "$LOG/model_build.log" 2>&1

for line in "dp|dot_product|dp" "fir|fir_filter|fir_test" "fft|fft|fft_test"; do
  IFS='|' read -r name kernel prefix <<<"$line"
  d="$B/$name"
  for e in "${prefix}_starbug_kw" "${prefix}_starbug_kw_warm"; do
    make -s -f "$WALLY/testbench/Makefile" "$d/$e.elf.memfile" "$d/$e.elf.objdump.addr" >/dev/null
    timeout 300 spike --isa=rv32gc "$d/$e.elf" > "$LOG/spike_$e.log" 2>&1
    ( cd "$VDIR" && "$MODEL" +TEST="$e.elf" +ElfFile="$d/$e.elf" ) > "$LOG/starbug_$e.log" 2>&1
    printf '%-26s spike: %-60s\n%-26s RTL:   %s\n' "$e" "$(grep -a -o 'KWRAP.*' "$LOG/spike_$e.log" | tail -1)" "" \
      "$(grep -a -o 'KWRAP.*' "$LOG/starbug_$e.log" | tail -1)"
  done
  # 2.3 static check on the plain Makefile ELF
  python3 "$CHECK" "$d/${prefix}_starbug.elf" --objdump "$(command -v riscv64-unknown-elf-objdump)" \
    --warnings --json "$LOG/bundle_check_$name.json" > "$LOG/bundle_check_$name.txt" 2>&1
  echo "bundle_check $name: exit=$? $(grep -a -i -m3 -E 'unsafe|error|bundles' "$LOG/bundle_check_$name.txt" | tr '\n' ' ')"
  # bundle acceptance on RTL
  e="${prefix}_starbug_kw"
  ( cd "$VDIR" && "$MODEL" +TEST="$e.elf" +ElfFile="$d/$e.elf" +STARBUG_VLIW_DEBUG ) > "$d/debug_$e.log" 2>&1
  python3 "$TRACE" "$d/debug_$e.log" "$d/$e.elf.dis" --func "$kernel" > "$LOG/bundle_trace_$name.txt"
  tail -1 "$LOG/bundle_trace_$name.txt"
done
sed -i "s#$HOME#~#g" "$LOG"/*.log "$LOG"/*.txt 2>/dev/null
