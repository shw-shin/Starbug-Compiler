#!/usr/bin/env bash
# run_questa.sh: Starbug benchmark runs on Questa for comparison with Verilator (plan 2.8;
# reused unchanged for plan 4.3: final phase-4 ELFs, all on the starbug config).
#
# RTL: rtl/A_lock-base (the team's published lm/fp; 1.10 showed it equals the Verilator-fixed
# RTL cycle for cycle). Each config in runs.txt is compiled once (compile.do, same options as
# wally.do), then every run is one vsim with +ElfFile, one log each.
# runs.txt: "<config> <elf file name in elfs/>" per line.
#
# Usage:   bash run_questa.sh                 # all runs
#          ONLY=fir_f32_taps256_n128 bash run_questa.sh   # only runs whose ELF name contains this
# Output:  results/<config>/<elf>.log, results/summary.tsv (same columns as the local
#          Verilator summary), results-<host>-<date>.tar.gz to bring back.
# Needs:   vsim on PATH (vlog/vopt run inside vsim) and a Questa license (check_env.sh).
set -u
HERE="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
RES="$HERE/results"

# Only one run at a time: runs share rtl/A_lock-base/sim/questa/wkdir.
exec 9>"$HERE/.run_questa.lock"
if ! flock -n 9; then
  echo "run_questa.sh is already running in $HERE; not starting a second one." >&2
  exit 1
fi
if [[ -e $RES/summary.tsv ]]; then
  echo "results/ from an earlier run exists. Move or delete it first:  rm -rf results results-*.tar.gz" >&2
  exit 1
fi
command -v vsim >/dev/null 2>&1 || { echo "vsim not on PATH; run check_env.sh" >&2; exit 1; }
mkdir -p "$RES"
export MTI_VCO_MODE=64
ONLY="${ONLY:-}"

{
  echo "run_questa.sh started $(date '+%F %T') on $(hostname)"
  vsim -version 2>&1 | head -1
  echo "ONLY=$ONLY"
} | tee "$RES/run_info.txt"

export WALLY="$HERE/rtl/A_lock-base"
cd "$WALLY/sim/questa" || exit 1
mkdir -p wkdir logs

printf 'config\telf\trc\twall_s\tresult\tCCNT\tSNR\tend_ns\n' > "$RES/summary.tsv"
for cfg in $(awk '!/^#/ && NF {print $1}' "$HERE/runs.txt" | sort -u); do
  mkdir -p "$RES/$cfg"
  t0=$SECONDS
  vsim -c -do "do $HERE/compile.do $cfg" > "$RES/$cfg/compile.log" 2>&1
  if ! grep -q "XCHECK_COMPILE_DONE $cfg" "$RES/$cfg/compile.log"; then
    echo "== $cfg: compile FAILED (see results/$cfg/compile.log)" | tee -a "$RES/run_info.txt"
    continue
  fi
  echo "== $cfg: compiled in $((SECONDS - t0))s" | tee -a "$RES/run_info.txt"
  awk -v c="$cfg" '!/^#/ && $1 == c {print $2}' "$HERE/runs.txt" | while read -r elf; do
    [[ -n $ONLY && $elf != *"$ONLY"* ]] && continue
    name=${elf%.elf}
    log="$RES/$cfg/$name.log"
    t0=$SECONDS
    vsim -c -lib "wkdir/${cfg}_xcheck" testbenchopt +TEST="$name" +ElfFile="$HERE/elfs/$elf" \
         -fatal 7 -suppress 3829 \
         -do "onbreak {resume}; onerror {quit -f}; run -all; quit -f" > "$log" 2>&1
    rc=$?; dt=$((SECONDS - t0))
    r=$(grep -a -o -E 'TEST (PASS|FAIL)' "$log" | tail -1)
    ccnt=$(grep -a -o -E 'CCNT *= *[0-9]+' "$log" | tail -1 | grep -o '[0-9]*$')
    snr=$(grep -a -o -E 'SNR *= *-?[0-9]+' "$log" | tail -1 | grep -o -- '-\?[0-9]*$')
    tns=$(grep -a -o -E 'Time: [0-9]+ ns' "$log" | tail -1 | grep -o '[0-9]\+')
    printf '%s\t%s\t%s\t%s\t%s\t%s\t%s\t%s\n' "$cfg" "$name" "$rc" "$dt" "${r:--}" "${ccnt:--}" "${snr:--}" "${tns:--}" \
      | tee -a "$RES/summary.tsv"
  done
done
rm -rf "$WALLY/sim/questa/wkdir"

echo "finished $(date '+%F %T')" | tee -a "$RES/run_info.txt"
cd "$HERE"
out="results-$(hostname -s)-$(date +%Y%m%d-%H%M).tar.gz"
tar czf "$out" results
echo
echo "Bring this file back to ~/Starbug:  $HERE/$out"
