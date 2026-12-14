#!/usr/bin/env python3
"""int_check.py (plan 4.3): the team's integer kernels in an RTL log directory: cycles and
checksum per kernel, checksum compared with clang scalar on starbug_scalar (3.5 logs),
speedup = clang scalar cycles / cycles (team run_bench.py definition).
Usage: int_check.py LOGDIR [GLOB]   (default 'starbug__*.log'; only the 13 kernel names are kept)"""
import glob, math, os, re, sys
WS = os.environ["STARBUG_WS"]
RE = re.compile(r"STARBUG_BENCH\s+name=(\S+)\s+cycles=(\d+)\s+instret=(\d+)\s+checksum=([0-9a-fA-F]+)")
def get(p):
    m = RE.search(open(p, errors="replace").read()); return (int(m.group(2)), m.group(4).lower()) if m else None
base = {p.rsplit("__", 1)[1][:-4]: get(p) for p in glob.glob(f"{WS}/build/experiments/2026-11-28-validation-gaps/verilator_int/starbug_scalar__build__baseline__*.log")}
pat = sys.argv[2] if len(sys.argv) > 2 else "starbug__*.log"
runs = {k: get(p) for p in glob.glob(os.path.join(sys.argv[1], pat)) if (k := p.rsplit("__", 1)[1][:-4]) in base}
print("| kernel | clang scalar | starbug | speedup | checksum = scalar |"); print("|---|---:|---:|---:|---|")
sp, ok = [], 0
for k in sorted(runs):
    r, b = runs[k], base[k]
    good = r is not None and r[1] == b[1]; ok += good
    sp.append(b[0] / r[0])
    print(f"| `{k}` | {b[0]:,} | {r[0]:,} | {b[0]/r[0]:.3f} | {'yes' if good else 'NO'} |")
print(f"| **geomean ({len(sp)})** | | | **{math.exp(sum(map(math.log, sp))/len(sp)):.3f}** | {ok}/{len(runs)} |")
