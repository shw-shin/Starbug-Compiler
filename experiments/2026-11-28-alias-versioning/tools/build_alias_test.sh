#!/usr/bin/env bash
# build_alias_test.sh (plan 4.2, candidate 2): build alias_test/ (overlapping-pointer
# correctness test) inside a copy of the embench_starbug tree, with the flags of each
# variant (same names as build.sh: ref, ilN, iaN, with optional -na suffix; 'lie' = ref
# with the test kernels declared restrict: a negative control that must FAIL).
# Usage: source scripts/env.sh; build_alias_test.sh VARIANT...
#   -> build/experiments/2026-11-28-alias-versioning/alias_test/<variant>/.../alias_test_starbug.elf
set -euo pipefail
: "${STARBUG_WS:?source scripts/env.sh first}"
HERE="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
EXP="$(dirname "$HERE")"
REF="-mllvm -starbug-vliw-layout-predict-cond-branch=false -mllvm -starbug-vliw-layout-branch-fixpoint=true"
for w in "$@"; do
  v=$w; NA=""
  [[ $v == *-na ]] && { NA="-fno-associative-math"; v=${v%-na}; }
  case $v in
    ref) X="$REF" ;;
    lie) X="$REF -DALIAS_TEST_LIE=restrict" ;;
    il*) X="$REF -mllvm -starbug-vliw-scalar-interleave=${v#il} -mllvm -force-vector-interleave=${v#il}" ;;
    ia*) X="$REF -mllvm -starbug-vliw-scalar-interleave=${v#ia}" ;;
    *) echo "unknown variant $v"; exit 2 ;;
  esac
  OUT="$STARBUG_WS/build/experiments/2026-11-28-alias-versioning/alias_test/$w"
  rm -rf "$OUT"; mkdir -p "$OUT"
  cp -r "$WALLY/examples/C/common" "$OUT/"
  mkdir -p "$OUT/embench_starbug"; cp -r "$WALLY/examples/C/embench_starbug/common" "$OUT/embench_starbug/"
  cp -r "$EXP/alias_test" "$OUT/embench_starbug/"
  make -C "$OUT/embench_starbug/alias_test" starbug-compile STARBUG_LLVM_BUILD="$STARBUG_LLVM" \
    EXTRA="$X $NA -Rpass=loop-vectorize" > "$OUT/build.log" 2>&1
  make -C "$OUT/embench_starbug/alias_test" verify-starbug \
    BUNDLE_CHECK="$STARBUG_WS/compiler/starbug-llvm/tools/starbug_bundle_check.py" > "$OUT/verify.log" 2>&1 || true
  echo "$w: $(grep -c 'interleaved loop' "$OUT/build.log") interleaved loops; $(grep 'UNSAFE' "$OUT/verify.log" | tr -s ' ')"
done
