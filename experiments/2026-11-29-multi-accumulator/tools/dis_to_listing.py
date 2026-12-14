#!/usr/bin/env python3
"""dis_to_listing.py (plan 4.2, candidate 6): turn the hottest fmadd loop (>= 16 fmadd, no
stores) of an objdump listing of one function into the hot-listing format that
experiments/2026-11-28-kernel-bottlenecks/tools/loop_model.py reads (no Spike counts:
column 1 is 0). Marks: H = hint, lane index for bundle members, '.' scalar; '*' on a hint
whose bundle crosses a 64 B line (declined).
Usage: dis_to_listing.py FUNC.dis > listing.txt"""
import re, sys
L = [x for x in open(sys.argv[1]).read().splitlines() if re.match(r"\s*[0-9a-f]+:", x)]
A = [int(x.split(":")[0], 16) for x in L]
best = None
for i, l in enumerate(L):
    m = re.search(r"\s(bne|bltu|bnez|blt|bgeu|beq|bgtu|beqz)\s.*?([0-9a-f]+) <", l)
    if not m or int(m.group(2), 16) >= A[i]:
        continue
    t = int(m.group(2), 16)
    body = [j for j in range(len(L)) if t <= A[j] <= A[i]]
    txt = [L[j] for j in body]
    if sum("fmadd" in x for x in txt) >= 16 and not any("fsw" in x for x in txt) and (best is None or len(body) < len(best)):
        best = body
def cls(ins):
    op = ins.split()[0]
    if op.startswith("c.li") and "zero" in ins: return "hint"
    if op in ("flw", "lw", "lh", "lhu", "lb", "lbu"): return "load"
    if op in ("fsw", "sw", "sh", "sb"): return "store"
    if op.startswith("f") and not op.startswith("fmv"): return "fpu"
    if op.startswith("b") or op.startswith("j"): return "branch"
    if op.startswith(("mul", "div", "rem")): return "mul"
    return "alu"
nxt = {j: (A[j + 1] if j + 1 < len(A) else A[j] + 4) for j in best}
k = 0
while k < len(best):
    j = best[k]; ins = L[j].split("\t", 1)[1].strip(); c = cls(ins)
    if c == "hint":
        n = int(ins.split(",")[-1]); last = best[k + n]
        strad = (A[j] // 64) != ((nxt[last] - 1) // 64)
        print(f"{0:8d}  {A[j]:08x}  H{'*' if strad else ' '} hint    {ins}")
        for q in range(1, n + 1):
            jj = best[k + q]; ii = L[jj].split("\t", 1)[1].strip()
            print(f"{0:8d}  {A[jj]:08x}  {q-1}  {cls(ii):7s} {ii}")
        k += 1 + n
    else:
        print(f"{0:8d}  {A[j]:08x}  .  {c:7s} {ins}")
        k += 1
