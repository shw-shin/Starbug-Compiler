#!/usr/bin/env bash
# run_questa.sh: Questa cross-check of the Starbug RTL (plan 1.10).
#
# For each RTL variant (A = original lm/fp, B = with the Verilator fix) and each
# configuration (starbug, rv32gc): compile once (compile.do, same options as
# wally.do), then run every ELF of that configuration with vsim, one log per run.
#
# Usage:   bash run_questa.sh            # everything (about 1 hour, estimate)
#          VARIANTS=A bash run_questa.sh # only variant A
#          ONLY=forwarding_probe bash run_questa.sh   # only ELFs whose name contains this
# Output:  results/<variant>/<config>/<elf>.log, results/summary.txt, and
#          results-<host>-<date>.tar.gz to bring back.
# Needs:   vsim on PATH (vlog/vopt run inside vsim) and a Questa license (check_env.sh).
set -u
HERE="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
RES="$HERE/results"

# Only one run at a time: two runs share rtl/*/sim/questa/wkdir and break each other.
exec 9>"$HERE/.run_questa.lock"
if ! flock -n 9; then
  echo "run_questa.sh is already running in $HERE; not starting a second one." >&2
  exit 1
fi
if [[ -e $RES/summary.txt ]]; then
  echo "results/ from an earlier run exists. Move or delete it first:  rm -rf results results-*.tar.gz" >&2
  exit 1
fi
mkdir -p "$RES"
export MTI_VCO_MODE=64

command -v vsim >/dev/null 2>&1 || { echo "vsim not on PATH; run check_env.sh" >&2; exit 1; }

VARIANTS="${VARIANTS:-A B}"
ONLY="${ONLY:-}"

# config -> ELFs (file names in elfs/)
STARBUG_ELFS=(
  forwarding_probe.elf fp_vliw_probe.elf bundle_gap_probe.elf
  dp_scalar_wally_kw.elf dp_vliw_wally_kw.elf dp_empty_wally_kw.elf
  fir_test_scalar_wally_kw.elf fir_test_vliw_wally_kw.elf fir_test_empty_wally_kw.elf
  fft_test_scalar_wally_kw.elf fft_test_vliw_wally_kw.elf fft_test_empty_wally_kw.elf
  dp_scalar_wally_kw_warm.elf dp_vliw_wally_kw_warm.elf dp_empty_wally_kw_warm.elf
  fft_test_scalar_wally_kw_warm.elf fft_test_vliw_wally_kw_warm.elf fft_test_empty_wally_kw_warm.elf
)
RV32GC_ELFS=(forwarding_probe.elf fp_vliw_probe.elf bundle_gap_probe.elf)
# one extra run with the bundle debug print (large log), starbug only
DEBUG_ELF=forwarding_probe.elf

{
  echo "run_questa.sh started $(date '+%F %T') on $(hostname)"
  vsim -version 2>&1 | head -1
  echo "VARIANTS=$VARIANTS ONLY=$ONLY"
} | tee "$RES/run_info.txt"

run_one() {  # variant config elf [extra plusargs] [log suffix]
  local v=$1 cfg=$2 elf=$3 extra=${4:-} suf=${5:-}
  local log="$RES/$v/$cfg/${elf%.elf}${suf}.log"
  local t0=$SECONDS
  vsim -c -lib "wkdir/${cfg}_xcheck" testbenchopt \
       +TEST="$elf" +ElfFile="$HERE/elfs/$elf" $extra \
       -fatal 7 -suppress 3829 \
       -do "onbreak {resume}; onerror {quit -f}; run -all; quit -f" > "$log" 2>&1
  local rc=$? dt=$((SECONDS - t0))
  local res
  res=$(grep -a -o -E 'summary: [0-9]+/[0-9]+ failed|KWRAP [a-z_]+ call=[0-9]+ cycles=[0-9]+' "$log" | tail -1)
  printf '%-2s %-8s %-36s rc=%-3s %4ss  %s\n' "$v" "$cfg" "${elf}${suf}" "$rc" "$dt" "${res:-<no result line>}" \
    | tee -a "$RES/summary.txt"
}

for v in $VARIANTS; do
  case $v in
    A) vdir=A_lock-base ;;
    B) vdir=B_starbug-verilator ;;
    *) echo "unknown variant $v" >&2; continue ;;
  esac
  export WALLY="$HERE/rtl/$vdir"
  cd "$WALLY/sim/questa" || exit 1
  mkdir -p wkdir logs
  for cfg in starbug rv32gc; do
    mkdir -p "$RES/$v/$cfg"
    echo "== $v $cfg: compile" | tee -a "$RES/summary.txt"
    t0=$SECONDS
    vsim -c -do "do $HERE/compile.do $cfg" > "$RES/$v/$cfg/compile.log" 2>&1
    if ! grep -q "XCHECK_COMPILE_DONE $cfg" "$RES/$v/$cfg/compile.log"; then
      echo "   compile FAILED (see results/$v/$cfg/compile.log)" | tee -a "$RES/summary.txt"
      continue
    fi
    echo "   compiled in $((SECONDS - t0))s" | tee -a "$RES/summary.txt"
    if [[ $cfg == starbug ]]; then elfs=("${STARBUG_ELFS[@]}"); else elfs=("${RV32GC_ELFS[@]}"); fi
    for elf in "${elfs[@]}"; do
      [[ -n $ONLY && $elf != *"$ONLY"* ]] && continue
      run_one "$v" "$cfg" "$elf"
    done
    if [[ $cfg == starbug && ( -z $ONLY || $DEBUG_ELF == *"$ONLY"* ) ]]; then
      run_one "$v" "$cfg" "$DEBUG_ELF" "+STARBUG_VLIW_DEBUG" "_debug"
      # keep only the bundle lines and the program output; the full log is large
      d="$RES/$v/$cfg/${DEBUG_ELF%.elf}_debug.log"
      grep -a "STARBUGDBG D" "$d" > "${d%.log}.D_lines.txt"
      gzip -f "$d"
    fi
  done
  rm -rf "$WALLY/sim/questa/wkdir"   # compiled libraries are large and not needed afterwards
done

echo "finished $(date '+%F %T')" | tee -a "$RES/run_info.txt"
cd "$HERE"
out="results-$(hostname -s)-$(date +%Y%m%d-%H%M).tar.gz"
tar czf "$out" results
echo
echo "Bring this file back to ~/Starbug:  $HERE/$out"
