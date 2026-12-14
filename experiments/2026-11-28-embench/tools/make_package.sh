#!/usr/bin/env bash
# make_package.sh: package the CMSIS-DSP runs for server Questa (plan 2.8).
#
# Same approach as experiments/2026-11-27-questa-crosscheck (1.10), with:
#   - one RTL only: rtl/A_lock-base (team's published lm/fp; A = B shown in 1.10)
#   - the ELFs of runlist.txt (built by tools/build.sh), flattened into elfs/ with their
#     .memfile/.objdump/.objdump.addr/.objdump.lab (made by build.sh, incl. the objdump
#     fallback), so the server needs no RISC-V tools; mtimes kept so make sees them current
#   - runs.txt = runlist.txt with ELF paths reduced to file names
#
# Usage: source scripts/env.sh; make_package.sh  -> build/questa-embench/starbug-embench-<date>.tar.gz
set -euo pipefail
HERE="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
EXP="$(dirname "$HERE")"
: "${STARBUG_WS:?source scripts/env.sh first}"
CVW="$STARBUG_WS/hw/cvw"
OUTDIR="$STARBUG_WS/build/questa-embench"
PKG="$OUTDIR/starbug-embench"
rm -rf "$PKG"; mkdir -p "$PKG/rtl/A_lock-base/addins/verilog-ethernet" "$PKG/elfs"

dst="$PKG/rtl/A_lock-base"
git -C "$CVW" archive lock-base src testbench config sim/questa bin/extractFunctionRadix.sh | tar x -C "$dst"
eth=$(git -C "$CVW" ls-tree lock-base addins/verilog-ethernet | awk '{print $3}')
git -C "$CVW/addins/verilog-ethernet" archive "$eth" rtl lib COPYING README.md | tar x -C "$dst/addins/verilog-ethernet"

: > "$PKG/runs.txt"
grep -v '^\s*#' "$EXP/runlist.txt" | awk 'NF' | sed "s#\\\$STARBUG_WS#$STARBUG_WS#g" | while read -r cfg elf; do
  b=$(basename "$elf")
  if [[ ! -e $PKG/elfs/$b ]]; then
    for ext in "" .memfile .objdump .objdump.addr .objdump.lab; do cp -p "$elf$ext" "$PKG/elfs/"; done
  fi
  echo "$cfg $b" >> "$PKG/runs.txt"
done
# the runtime make must find everything up to date
( cd "$PKG/elfs" && for e in *.elf; do
    make -q -f "$CVW/testbench/Makefile" "$e.memfile" "$e.objdump.addr" || { echo "not up to date: $e" >&2; exit 1; }
  done )

cp "$EXP/questa-pkg/compile.do" "$EXP/questa-pkg/run_questa.sh" "$EXP/questa-pkg/check_env.sh" "$PKG/"
cp "$EXP/questa-pkg/README_SERVER.md" "$PKG/README.md"
cp "$EXP/questa-pkg/README_SERVER.ko.md" "$PKG/README.ko.md"
chmod +x "$PKG/run_questa.sh" "$PKG/check_env.sh"
( cd "$PKG" && find . -type f ! -name MANIFEST.sha256 -print0 | sort -z | xargs -0 sha256sum > MANIFEST.sha256 )

echo "runs: $(wc -l < "$PKG/runs.txt"), ELFs: $(ls "$PKG/elfs" | grep -c '\.elf$')"
tarball="$OUTDIR/starbug-embench-$(date +%Y%m%d).tar.gz"
tar czf "$tarball" -C "$OUTDIR" starbug-embench
sha256sum "$tarball" | tee "$tarball.sha256"
du -h "$tarball"
