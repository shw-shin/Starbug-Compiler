#!/usr/bin/env python3
"""inner_loop.py (plan 4.2, candidate 1): print the smallest backward-branch loop of an
objdump listing (one function) that holds >= 8 fsw and >= 8 fmadd (the lms update loop),
then a line '# N lines, H hints'.
Usage: objdump -d --no-show-raw-insn ELF | awk '/<arm_lms_f32>:/,/^$/' > f.dis
       inner_loop.py f.dis
"""
import re
import sys

L = [x for x in open(sys.argv[1]).read().splitlines() if re.match(r"\s*[0-9a-f]+:", x)]
A = [int(x.split(":")[0], 16) for x in L]
best = None
for i, l in enumerate(L):
    m = re.search(r"\s(bne|bltu|bnez|blt|bgeu|beq)\s.*?([0-9a-f]+) <", l)
    if not m:
        continue
    tgt = int(m.group(2), 16)
    if tgt >= A[i]:
        continue
    body = [L[j] for j in range(len(L)) if tgt <= A[j] <= A[i]]
    if (sum("fsw" in x for x in body) >= 8 and sum("fmadd" in x for x in body) >= 8
            and (best is None or len(body) < len(best))):
        best = body
if best is None:
    sys.exit("no loop with >= 8 fsw and >= 8 fmadd")
print("\n".join(best))
print(f"# {len(best)} lines, {sum('c.li' in x and 'zero' in x for x in best)} hints")
