#!/usr/bin/env bash
# same_code.sh (plan 4.3): compare the full disassembly (objdump -d, header line dropped)
# of every ELF matching DIR_A/GLOB with the file of the same relative path under DIR_B.
# Usage: source scripts/env.sh; same_code.sh LABEL DIR_A DIR_B GLOB
set -uo pipefail
label=$1 A=$2 B=$3 glob=$4
n=0 same=0 diff=""
for a in $A/$glob; do
  r=${a#"$A"/}; b="$B/$r"; n=$((n+1))
  if [[ -f $b ]] && cmp -s <(riscv64-unknown-elf-objdump -d "$a" | tail -n +3) <(riscv64-unknown-elf-objdump -d "$b" | tail -n +3); then
    same=$((same+1))
  else diff="$diff $r"; fi
done
echo "$label: identical $same/$n${diff:+ (differ:$diff)}"
