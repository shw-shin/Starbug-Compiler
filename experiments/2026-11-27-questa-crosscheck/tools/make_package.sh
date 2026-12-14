#!/usr/bin/env bash
# make_package.sh: build the self-contained package for the server Questa run (plan 1.10).
#
# Contents of starbug-xcheck/:
#   rtl/A_lock-base/            cvw lm/fp as published (tag lock-base, a3daf96b4)
#   rtl/B_starbug-verilator/    same + the Verilator fix (branch starbug-verilator)
#       each: src/ testbench/ config/ sim/questa/ bin/extractFunctionRadix.sh
#             addins/verilog-ethernet/{rtl,lib} (submodule at the commit pinned by cvw)
#   elfs/   the ELFs + .memfile/.objdump/.objdump.addr/.objdump.lab, generated here
#           with $WALLY/testbench/Makefile (the same make the testbench calls at run
#           time), so the server needs no RISC-V tools
#   compile.do run_questa.sh check_env.sh README.md README.ko.md MANIFEST.sha256
#
# Usage: source scripts/env.sh; make_package.sh   -> build/questa-xcheck/starbug-xcheck-<date>.tar.gz
set -euo pipefail
HERE="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
EXP="$(dirname "$HERE")"
: "${STARBUG_WS:?source scripts/env.sh first}"
CVW="$STARBUG_WS/hw/cvw"
OUTDIR="$STARBUG_WS/build/questa-xcheck"
PKG="$OUTDIR/starbug-xcheck"
HB="$STARBUG_WS/build/experiments/2026-11-27-handsched-bench"

rm -rf "$PKG"
mkdir -p "$PKG/rtl" "$PKG/elfs"

export_rtl() {  # ref dir
  local ref=$1 dst="$PKG/rtl/$2"
  mkdir -p "$dst/addins/verilog-ethernet"
  git -C "$CVW" archive "$ref" src testbench config sim/questa bin/extractFunctionRadix.sh | tar x -C "$dst"
  local eth
  eth=$(git -C "$CVW" ls-tree "$ref" addins/verilog-ethernet | awk '{print $3}')
  # only what wally.do compiles (rtl/, lib/); example/ has symlink loops
  git -C "$CVW/addins/verilog-ethernet" archive "$eth" rtl lib COPYING README.md | tar x -C "$dst/addins/verilog-ethernet"
  echo "rtl $2: $(git -C "$CVW" rev-parse --short "$ref") (verilog-ethernet ${eth:0:9})"
}
export_rtl lock-base A_lock-base
export_rtl starbug-verilator B_starbug-verilator
echo "A vs B differ in:"
diff -rq "$PKG/rtl/A_lock-base" "$PKG/rtl/B_starbug-verilator" | sed "s/^/  /" || true   # diff exits 1 when files differ (expected)

# ELFs (same files as the local Verilator baseline)
ELFS=(
  "$CVW/examples/C/forwarding_probe/forwarding_probe.elf"
  "$CVW/examples/C/fp_vliw_probe/fp_vliw_probe.elf"
  "$EXP/../2026-11-27-bundle-issue/bundle_gap_probe/bundle_gap_probe.elf"
)
for b in dp fir fft; do
  for v in scalar vliw empty; do
    ELFS+=("$(ls "$HB/$b/"*"_${v}_wally_kw.elf")")
    [[ $b != fir ]] && ELFS+=("$(ls "$HB/$b/"*"_${v}_wally_kw_warm.elf")")
  done
done
for e in "${ELFS[@]}"; do
  cp -p "$e" "$PKG/elfs/"
done
(
  cd "$PKG/elfs"
  export PATH="$CVW/bin:$PATH"       # extractFunctionRadix.sh
  for e in *.elf; do
    make -s -f "$CVW/testbench/Makefile" "$e.memfile" "$e.objdump.addr" >/dev/null
    # the run-time call must find everything up to date
    make -q -f "$CVW/testbench/Makefile" "$e.memfile" "$e.objdump.addr" \
      || { echo "not up to date: $e" >&2; exit 1; }
    [[ -s $e.objdump.lab ]] || { echo "missing $e.objdump.lab" >&2; exit 1; }
  done
)
echo "elfs: $(ls "$PKG/elfs" | grep -c '\.elf$') ELFs"

cp "$EXP/pkg/compile.do" "$EXP/pkg/run_questa.sh" "$EXP/pkg/check_env.sh" "$PKG/"
cp "$EXP/pkg/README_SERVER.md" "$PKG/README.md"
cp "$EXP/pkg/README_SERVER.ko.md" "$PKG/README.ko.md"
chmod +x "$PKG/run_questa.sh" "$PKG/check_env.sh"
( cd "$PKG" && find . -type f ! -name MANIFEST.sha256 -print0 | sort -z | xargs -0 sha256sum > MANIFEST.sha256 )

stamp=$(date +%Y%m%d)
tarball="$OUTDIR/starbug-xcheck-$stamp.tar.gz"
tar czf "$tarball" -C "$OUTDIR" starbug-xcheck
sha256sum "$tarball" | tee "$tarball.sha256"
du -h "$tarball"
