#!/usr/bin/env python3
"""loop_model.py (plan 3.3): in-order issue model of one loop iteration, from a hot listing.

Model (each rule measured on the starbug RTL, 1.9 / 3.4 / 3.3 probes):
  * an accepted bundle issues in 1 cycle and its hint costs nothing (fetched with the bundle);
  * a bundle crossing a 64 B line is declined: the hint is a 1-cycle NOP, members run scalar;
  * a scalar instruction takes 1 cycle;
  * results: load -> use 2 cycles, FP (fmadd etc.) -> use 2 cycles, integer ALU 1 cycle;
  * a load issued in the cycle right after a store waits 1 cycle (store_load probe);
  * the taken back-edge branch costs 2 extra cycles (branch prediction is off).
Registers carry over from the previous iteration (the model runs 3 iterations, reports the last).
Usage: loop_model.py LISTING [--range START END]   (LISTING = hot_listing.py output)
"""
import os, re, sys

LAT = {"load": 2, "fpu": 2, "fpdiv": 2, "mul": 2}
rows = []
for ln in open(sys.argv[1]):
    m = re.match(r"\s*(\d+)\s+([0-9a-f]+)\s+(\S)(\*| )\s+(\S+)\s+(.*)", ln.rstrip("\n"))
    if m:
        rows.append((int(m.group(2), 16), m.group(3), m.group(4) == "*", m.group(5), m.group(6)))
if "--range" in sys.argv:
    i = sys.argv.index("--range"); lo, hi = int(sys.argv[i + 1], 16), int(sys.argv[i + 2], 16)
    rows = [r for r in rows if lo <= r[0] <= hi]

# The listing has no encodings, so register sets come from the operand text: the first
# operand is the destination for everything except stores and branches.
def regs(cls, text):
    ops = [o.strip() for o in re.split(r"[,\s()]+", text.split("\t", 1)[1] if "\t" in text else text.split(None, 1)[1]) if o.strip()]
    ops = [o for o in ops if re.fullmatch(r"[a-z]+\d*", o) and not o.startswith("8000")]
    if cls in ("store", "branch"):
        return set(), set(ops)
    return {ops[0]} - {"zero"}, set(ops[1:])

groups = []          # list of (kind, [(cls, writes, reads)])
i = 0
while i < len(rows):
    a, mark, strad, cls, text = rows[i]
    if mark == "H":
        n = int(text.split(",")[-1])
        members = [(r[3],) + regs(r[3], r[4]) for r in rows[i + 1:i + 1 + n]]
        if strad:
            groups.append(("nop", []))
            groups += [("scalar", [m]) for m in members]
        else:
            groups.append(("bundle", members))
        i += 1 + n
    else:
        groups.append(("scalar", [(cls,) + regs(cls, text)]))
        i += 1

avail, t, last_store = {}, 0, -9
for it in range(3):
    start_t = t
    stalls = 0
    for kind, members in groups:
        ready = max([avail.get(r, 0) for m in members for r in m[2]] + [t])
        if any(m[0] == "load" for m in members) and ready == last_store + 1:
            ready += 1
        if any(m[0] == "store" for m in members):
            last_store = ready
        stalls += ready - t
        for cls, w, _ in members:
            for r in w:
                avail[r] = ready + LAT.get(cls, 1)
        t = ready + 1
    t += 2                       # taken back-edge branch
    per_iter = t - start_t
issue = len(groups)
print(f"{os.path.basename(sys.argv[1])}: groups={issue} (+2 branch) stalls={stalls} -> model {per_iter} cycles/iter")
