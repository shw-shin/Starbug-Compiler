#!/usr/bin/env bash
# build_layout_options.sh: the 5 headline benchmarks with the layout pass ON but its two
# behaviour options changed, with and without linker relaxation (plan 2.7). Question: does
# any option setting reproduce the team's V2 numbers (02-results §1, §2.1) exactly?
#   predict_off   -mllvm -starbug-vliw-layout-predict-cond-branch=false
#   align_off     -mllvm -starbug-vliw-align-bundled-functions=false
#   both_off      both
#   cc_layout_off_norelax, cc_predict_off_norelax: -mno-relax also at compile time (VARIANTS=...)
# each as is ("<v>") and with -Wl,--no-relax -mno-relax ("<v>_norelax").
# Usage: source scripts/env.sh; build_layout_options.sh
set -euo pipefail
: "${STARBUG_WS:?source scripts/env.sh first}"
HERE="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
OUT="$STARBUG_WS/build/experiments/2026-11-28-llvm-diff"
EXP="$(dirname "$HERE")"
HEAD5="fir_f32_taps256_n128 biquad_cascade_df2T_f32_sos3_n128 lms_f32_taps256_n128 dct4_512_f32 rfft512_f32"
PRED='-mllvm -starbug-vliw-layout-predict-cond-branch=false'
ALIGN='-mllvm -starbug-vliw-align-bundled-functions=false'
# reuse side_files() from build_variants.sh
eval "$(sed -n '/^side_files() {/,/^}/p' "$HERE/build_variants.sh")"
OD=riscv64-unknown-elf-objdump

VARIANTS="${VARIANTS:-predict_off align_off both_off predict_off_norelax align_off_norelax both_off_norelax}"
for v in $VARIANTS; do
  d="$OUT/$v"
  rm -rf "$d"; mkdir -p "$d"
  cp -r "$WALLY/examples/C/common" "$WALLY/examples/C/embench_starbug" "$d/"
  cd "$d/embench_starbug"
  extra=""
  [[ $v == predict_off* || $v == both_off* || $v == cc_predict_off* ]] && extra+=" $PRED"
  [[ $v == align_off* || $v == both_off* ]] && extra+=" $ALIGN"
  # "cc*": also pass -mno-relax to clang at compile time (the doc only puts it in the link flags)
  [[ $v == cc_layout_off* ]] && extra+=" -mllvm -starbug-vliw-bundle-layout=false"
  [[ $v == cc_* ]] && extra+=" -mno-relax"
  args=(STARBUG_LLVM_BUILD="$STARBUG_LLVM" EXTRA="$extra")
  if [[ $v == *_norelax ]]; then
    lf=$(make -s -C fir_f32_taps256_n128 -p -n starbug-compile STARBUG_LLVM_BUILD="$STARBUG_LLVM" 2>/dev/null \
         | sed -n 's/^STARBUG_LINKFLAGS := //p' | head -1)
    args+=(STARBUG_LINKFLAGS="$lf -Wl,--no-relax -mno-relax")
  fi
  for b in $HEAD5; do make -C "$b" starbug-compile "${args[@]}"; done > "$EXP/logs/build_$v.log" 2>&1
  for b in $HEAD5; do side_files "$b/${b}_starbug.elf" 2>/dev/null; done
  echo "$v: EXTRA='$extra' $(ls */*_starbug.elf | wc -l) ELFs"
  cd - >/dev/null
done
sed -i "s#$HOME#~#g" "$EXP"/logs/build_*.log
