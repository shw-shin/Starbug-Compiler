#!/usr/bin/env bash
# run_bench.sh: run many ELFs on the cvw Verilator model, in parallel (plan 2.5).
#
# Instead of `wsim` (which rebuilds the same Verilator model for every ELF, ~40 s and
# ~240 MB each), the model is built ONCE per configuration as
#   $WALLY/sim/verilator/wkdir/<config>_shared/Vtestbench
# and run per ELF with +ElfFile=. The model does not depend on the ELF (checked in 1.10:
# identical results to wsim and to Questa). The ELF needs its .memfile/.objdump.addr/
# .objdump.lab side files (the testbench would run make for them; they are made here
# if missing).
#
# Run list: one run per line, "<config> <elf path> [extra +plusargs...]"; # comments ok.
# A literal $STARBUG_WS in the list is replaced by the workspace path.
# Output dir: one log per run (<config>__<run name>.log) and summary.tsv with
#   config  elf  rc  wall_s  result(TEST PASS/FAIL or summary line)  CCNT  SNR  end_us
#
# Usage: source scripts/env.sh; scripts/run_bench.sh RUNLIST OUTDIR [-j N]   (default -j 6)
set -u
[[ $# -ge 2 ]] || { sed -n '2,20p' "$0"; exit 2; }
RUNLIST=$1; OUT=$2; JOBS=6
[[ ${3:-} == -j ]] && JOBS=$4
: "${WALLY:?source scripts/env.sh first}"
VDIR="$WALLY/sim/verilator"
mkdir -p "$OUT"
LIST="$OUT/runlist.expanded"
grep -v '^\s*#' "$RUNLIST" | awk 'NF' | sed "s#\\\$STARBUG_WS#${STARBUG_WS:?}#g" > "$LIST"

# Run names: the ELF file name, or, if two ELFs in the list share a file name (e.g. the
# same benchmark built several ways in different folders), the ELF path relative to the
# common prefix of all ELF paths with "/" -> "__". The name is the log name and +TEST.
if [[ $(awk '{n=$2; sub(".*/","",n); print n}' "$LIST" | sort | uniq -d | wc -l) -gt 0 ]]; then
  PREFIX=$(awk '{print $2}' "$LIST" | awk 'NR==1{p=$0; next} {while (index($0,p)!=1) sub("[^/]*/?$","",p)} END{print p}')
  PREFIX=${PREFIX%/*}/
else
  PREFIX=""
fi
export PREFIX

# models, once per config
for cfg in $(awk '{print $1}' "$LIST" | sort -u); do
  m="$VDIR/wkdir/${cfg}_shared/Vtestbench"
  if ! make -C "$VDIR" -q WALLYCONF="$cfg" TEST=shared "$m" 2>/dev/null; then
    echo "building Verilator model for $cfg ..."
    make -C "$VDIR" WALLYCONF="$cfg" TEST=shared "$m" > "$OUT/model_$cfg.log" 2>&1 \
      || { echo "model build failed for $cfg (see $OUT/model_$cfg.log)" >&2; exit 1; }
  fi
done

run_one() {  # config elf [plusargs...]
  local cfg=$1 elf=$2; shift 2
  local name
  if [[ -n $PREFIX ]]; then name=${elf#"$PREFIX"}; name=${name%.elf}; name=${name//\//__}
  else name=$(basename "$elf" .elf); fi
  local log="$OUT/${cfg}__${name}.log"
  make -s -f "$WALLY/testbench/Makefile" "$elf.memfile" "$elf.objdump.addr" >/dev/null 2>&1
  local t0=$SECONDS
  ( cd "$VDIR" && "$VDIR/wkdir/${cfg}_shared/Vtestbench" +TEST="$name" +ElfFile="$elf" "$@" ) > "$log" 2>&1
  local rc=$? dt=$((SECONDS - t0))
  local res ccnt snr endus
  res=$(grep -a -o -E 'TEST (PASS|FAIL)|summary: [0-9]+/[0-9]+ failed' "$log" | tail -1)
  ccnt=$(grep -a -o -E 'CCNT *= *[0-9]+' "$log" | tail -1 | grep -o '[0-9]*$')
  snr=$(grep -a -o -E 'SNR *= *-?[0-9]+' "$log" | tail -1 | grep -o -- '-\?[0-9]*$')
  endus=$(grep -a -o -E '\$finish at [0-9]+us' "$log" | grep -o '[0-9]*')
  printf '%s\t%s\t%s\t%s\t%s\t%s\t%s\t%s\n' "$cfg" "$name" "$rc" "$dt" "${res:--}" "${ccnt:--}" "${snr:--}" "${endus:--}"
}
export -f run_one; export OUT VDIR WALLY

printf 'config\telf\trc\twall_s\tresult\tCCNT\tSNR\tend_us\n' > "$OUT/summary.tsv"
xargs -P "$JOBS" -L 1 bash -c 'run_one "$@"' _ < "$LIST" \
  | sort >> "$OUT/summary.tsv"
# logs go into the repository: write the home directory as ~
grep -rl "$HOME" "$OUT" 2>/dev/null | xargs -r sed -i "s#$HOME#~#g"
column -t -s $'\t' "$OUT/summary.tsv"
