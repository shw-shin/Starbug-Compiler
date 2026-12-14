#!/usr/bin/env bash
# build_ablation.sh: the team's 02-results §5 ablation (plan 3.1 (a)).
# Compiles the 4 kernel source files with the team's Makefile rule (same clang flags as
# starbug-compile) under the 7 settings of the team table, each with the layout pass off
# (the table predates the layout-pass commit) and with our baseline (layout on, predict off),
# then counts statically bundled instructions per object (count_bundled.py).
#   no -g: base / +FP / +FP+WAR          (-g0 appended after the Makefile's -gdwarf-2)
#   -g   : base / +FP / +FP+dbg / +FP+dbg+WAR
# "base" = the three ablation flags false (FP pinned to lane 0, DBG_VALUE ends the packet,
# WAR rejected); each "+" sets one back to its default (true).
# Usage: source scripts/env.sh; build_ablation.sh  -> logs/ablation.tsv
set -euo pipefail
: "${STARBUG_WS:?source scripts/env.sh first}"
HERE="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
EXP="$(dirname "$HERE")"
OUT="$STARBUG_WS/build/experiments/2026-11-28-claims-audit/ablation"
OBJS="arm_biquad_cascade_df2T_f32 arm_fir_f32 arm_cfft_radix8_f32 arm_dct4_f32"
FP='-mllvm -starbug-vliw-packetize-fp=false'
DBG='-mllvm -starbug-vliw-debug-instrs-transparent=false'
WAR='-mllvm -starbug-vliw-allow-intra-packet-war=false'
declare -A V=(
  [nog_base]="-g0 $FP $DBG $WAR" [nog_fp]="-g0 $DBG $WAR" [nog_fp_war]="-g0 $DBG"
  [g_base]="$FP $DBG $WAR" [g_fp]="$DBG $WAR" [g_fp_dbg]="$WAR" [g_fp_dbg_war]=""
)
ORDER="nog_base nog_fp nog_fp_war g_base g_fp g_fp_dbg g_fp_dbg_war"
declare -A L=([layout_off]="-mllvm -starbug-vliw-bundle-layout=false"
              [baseline]="-mllvm -starbug-vliw-layout-predict-cond-branch=false")

rm -rf "$OUT"; mkdir -p "$OUT"
cp -r "$WALLY/examples/C/common" "$WALLY/examples/C/embench_starbug" "$OUT/"
cd "$OUT/embench_starbug/fir_f32_taps256_n128"
printf 'layout\tvariant\tobject\tbundled\tbundles\thints\n' > "$EXP/logs/ablation.tsv"
: > "$EXP/logs/build_ablation.log"
for l in layout_off baseline; do
  for v in $ORDER; do
    d=".ab-$l-$v"
    make $(for o in $OBJS; do echo "$d/$o.o"; done) STARBUG_BUILD_DIR="$d" \
      STARBUG_LLVM_BUILD="$STARBUG_LLVM" EXTRA="${V[$v]} ${L[$l]}" >> "$EXP/logs/build_ablation.log" 2>&1
    python3 "$HERE/count_bundled.py" $(for o in $OBJS; do echo "$d/$o.o"; done) \
      | sed "s/^/$l\t$v\t/" >> "$EXP/logs/ablation.tsv"
  done
done
sed -i "s#$HOME#~#g" "$EXP/logs/build_ablation.log"
column -t -s $'\t' "$EXP/logs/ablation.tsv"
