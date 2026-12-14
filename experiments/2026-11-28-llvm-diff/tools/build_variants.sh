#!/usr/bin/env bash
# build_variants.sh: rebuild the Starbug LLVM benchmark ELFs under the team's A/B settings
# (starbug-llvm docs/paper/07-reproduction.md §3-4, 02-results.md §2) to locate where our
# LLVM numbers diverge from theirs (plan 2.7).
#
# Variants (each in its own copy of examples/C/{common,embench_starbug}):
#   layout_off          EXTRA="-mllvm -starbug-vliw-bundle-layout=false"
#   norelax_on          STARBUG_LINKFLAGS += -Wl,--no-relax -mno-relax   (as the doc says)
#   norelax_off         both
# (the default build, layout on + relax, is experiments/2026-11-28-embench)
# Then the testbench side files (with the objdump fallback from 2026-11-28-embench).
#
# Usage: source scripts/env.sh; build_variants.sh   -> build/experiments/2026-11-28-llvm-diff/<variant>/
set -euo pipefail
: "${STARBUG_WS:?source scripts/env.sh first}"
OUT="$STARBUG_WS/build/experiments/2026-11-28-llvm-diff"
EXP="$STARBUG_WS/experiments/2026-11-28-llvm-diff"
mkdir -p "$EXP/logs"
OD=riscv64-unknown-elf-objdump
LAYOUT_OFF='-mllvm -starbug-vliw-bundle-layout=false'

side_files() {  # elf (same logic as 2026-11-28-embench/tools/build.sh)
  local e=$1
  if ! $OD -S -D "$e" > "$e.objdump" 2>/dev/null; then
    $OD -S -d "$e" > "$e.objdump"
    for sec in $($OD -h "$e" | awk '$2 ~ /^\./{print $2}'); do
      $OD -h -j "$sec" "$e" | grep -q CODE && continue
      if out=$($OD -D -j "$sec" "$e" 2>/dev/null); then
        printf '%s\n' "$out" | sed -n '/^Disassembly of section/,$p' >> "$e.objdump"
      fi
    done
  fi
  make -s -f "$WALLY/testbench/Makefile" "$e.memfile" "$e.objdump.addr" >/dev/null
  grep -qx tohost "$e.objdump.lab" || { echo "no tohost label: $e" >&2; exit 1; }
}

for v in layout_off norelax_on norelax_off; do
  d="$OUT/$v"
  rm -rf "$d"; mkdir -p "$d"
  cp -r "$WALLY/examples/C/common" "$WALLY/examples/C/embench_starbug" "$d/"
  cd "$d/embench_starbug"
  rm -rf logs
  args=(STARBUG_LLVM_BUILD="$STARBUG_LLVM")
  [[ $v == *off ]] && args+=(EXTRA="$LAYOUT_OFF")
  if [[ $v == norelax* ]]; then
    # STARBUG_LINKFLAGS is computed in bench_common.mk; repeat its value and append the flags
    lf=$(make -s -C fir_f32_taps256_n128 -p -n starbug-compile STARBUG_LLVM_BUILD="$STARBUG_LLVM" 2>/dev/null \
         | sed -n 's/^STARBUG_LINKFLAGS := //p' | head -1)
    [[ -n $lf ]] || { echo "could not read STARBUG_LINKFLAGS" >&2; exit 1; }
    args+=(STARBUG_LINKFLAGS="$lf -Wl,--no-relax -mno-relax")
  fi
  make starbug-compile "${args[@]}" > "$EXP/logs/build_$v.log" 2>&1
  for e in */*_starbug.elf; do side_files "$e"; done
  echo "$v: $(ls */*_starbug.elf | wc -l) ELFs"
  cd - >/dev/null
done
sed -i "s#$HOME#~#g" "$EXP"/logs/build_*.log
