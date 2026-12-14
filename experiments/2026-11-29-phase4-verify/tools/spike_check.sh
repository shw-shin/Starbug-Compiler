#!/usr/bin/env bash
# spike_check.sh (plan 4.3): run every ELF of a runlist on Spike (sequential ISA model; a
# hint is a plain c.li x0 there) and compare the functional result with the RTL log of the
# same ELF: TEST PASS/FAIL, SNR, and the integer kernels' checksum. Cycle counts differ
# by design (Spike counts instructions) and are not compared.
# Usage: source scripts/env.sh; spike_check.sh RUNLIST RTL_LOGDIR OUTDIR
set -uo pipefail
RL=$1 RTL=$2 OUT=$3; mkdir -p "$OUT"
ext() {  # result|SNR|checksum from a log
  local r s c
  r=$(grep -a -o -E 'TEST (PASS|FAIL)' "$1" | tail -1)
  s=$(grep -a -o -E 'SNR *= *-?[0-9]+' "$1" | tail -1 | grep -o -- '-\?[0-9]*$')
  c=$(grep -a -o -E 'checksum=[0-9a-fA-F]+' "$1" | tail -1 | cut -d= -f2)
  echo "${r:--}|${s:--}|${c:--}"
}
n=0 ok=0
while read -r cfg elf; do
  [[ -z $cfg || $cfg == \#* ]] && continue
  elf=${elf//\$STARBUG_WS/$STARBUG_WS}; name=$(basename "$elf" .elf); n=$((n+1))
  timeout 600 spike --isa=rv32gc "$elf" > "$OUT/$name.log" 2>&1
  a=$(ext "$OUT/$name.log"); b=$(ext "$RTL/${cfg}__$name.log")
  if [[ $a == "$b" ]]; then ok=$((ok+1)); st=same; else st=DIFFER; fi
  printf '%-45s spike %-28s rtl %-28s %s\n' "$name" "$a" "$b" "$st"
done < "$RL"
echo "spike = RTL (result|SNR|checksum): $ok/$n"
