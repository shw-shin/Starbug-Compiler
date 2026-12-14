#!/usr/bin/env bash
# run_verilator_baseline.sh: run the package ELFs on local Verilator, as the baseline
# for the Questa cross-check. Same run list and log/summary format as pkg/run_questa.sh.
#
# Builds the Verilator model once per config (the model does not depend on the ELF)
# and runs it per ELF with +ElfFile, instead of wsim (which rebuilds per ELF).
# RTL = hw/cvw at its current checkout (must be branch starbug-verilator = variant B).
#
# Usage: source scripts/env.sh; run_verilator_baseline.sh [PKG_DIR]
#   PKG_DIR default: build/questa-xcheck/starbug-xcheck (made by make_package.sh)
set -u
HERE="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
EXP="$(dirname "$HERE")"
: "${WALLY:?source scripts/env.sh first}"
PKG="${1:-$STARBUG_WS/build/questa-xcheck/starbug-xcheck}"
RES="$EXP/verilator-baseline"
br=$(git -C "$WALLY" branch --show-current)
[[ $br == starbug-verilator ]] || { echo "hw/cvw is on '$br', expected starbug-verilator" >&2; exit 1; }

# same lists as pkg/run_questa.sh
STARBUG_ELFS=(
  forwarding_probe.elf fp_vliw_probe.elf bundle_gap_probe.elf
  dp_scalar_wally_kw.elf dp_vliw_wally_kw.elf dp_empty_wally_kw.elf
  fir_test_scalar_wally_kw.elf fir_test_vliw_wally_kw.elf fir_test_empty_wally_kw.elf
  fft_test_scalar_wally_kw.elf fft_test_vliw_wally_kw.elf fft_test_empty_wally_kw.elf
  dp_scalar_wally_kw_warm.elf dp_vliw_wally_kw_warm.elf dp_empty_wally_kw_warm.elf
  fft_test_scalar_wally_kw_warm.elf fft_test_vliw_wally_kw_warm.elf fft_test_empty_wally_kw_warm.elf
)
RV32GC_ELFS=(forwarding_probe.elf fp_vliw_probe.elf bundle_gap_probe.elf)
DEBUG_ELF=forwarding_probe.elf

rm -rf "$RES"; mkdir -p "$RES"
{
  echo "run_verilator_baseline.sh started $(date '+%F %T') on $(hostname)"
  verilator --version
  echo "cvw $(git -C "$WALLY" rev-parse --short HEAD) ($br), NONPROF=${NONPROF:-}"
} | tee "$RES/run_info.txt"

VDIR="$WALLY/sim/verilator"
run_one() {  # config elf [extra] [suffix]
  local cfg=$1 elf=$2 extra=${3:-} suf=${4:-}
  local log="$RES/$cfg/${elf%.elf}${suf}.log" t0=$SECONDS
  ( cd "$VDIR" && "$VDIR/wkdir/${cfg}_xcheck/Vtestbench" +TEST="$elf" +ElfFile="$PKG/elfs/$elf" $extra ) > "$log" 2>&1
  local rc=$? dt=$((SECONDS - t0)) res
  res=$(grep -a -o -E 'summary: [0-9]+/[0-9]+ failed|KWRAP [a-z_]+ call=[0-9]+ cycles=[0-9]+' "$log" | tail -1)
  printf '%-2s %-8s %-36s rc=%-3s %4ss  %s\n' V "$cfg" "${elf}${suf}" "$rc" "$dt" "${res:-<no result line>}" \
    | tee -a "$RES/summary.txt"
}

for cfg in starbug rv32gc; do
  mkdir -p "$RES/$cfg"
  echo "== V $cfg: build model" | tee -a "$RES/summary.txt"
  t0=$SECONDS
  make -C "$VDIR" WALLYCONF=$cfg TEST=xcheck "$VDIR/wkdir/${cfg}_xcheck/Vtestbench" > "$RES/$cfg/compile.log" 2>&1 \
    || { echo "   build FAILED" | tee -a "$RES/summary.txt"; continue; }
  echo "   built in $((SECONDS - t0))s" | tee -a "$RES/summary.txt"
  if [[ $cfg == starbug ]]; then elfs=("${STARBUG_ELFS[@]}"); else elfs=("${RV32GC_ELFS[@]}"); fi
  for elf in "${elfs[@]}"; do run_one "$cfg" "$elf"; done
  if [[ $cfg == starbug ]]; then
    run_one "$cfg" "$DEBUG_ELF" "+STARBUG_VLIW_DEBUG" "_debug"
    d="$RES/$cfg/${DEBUG_ELF%.elf}_debug.log"
    grep -a "STARBUGDBG D" "$d" > "${d%.log}.D_lines.txt"
    rm -f "$d"   # 145 MB; the D lines are what is compared
  fi
done
sed -i "s#$HOME#~#g" "$RES"/*/*.log "$RES"/run_info.txt
echo "finished $(date '+%F %T')" | tee -a "$RES/run_info.txt"
