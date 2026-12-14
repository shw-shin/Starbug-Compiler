#!/usr/bin/env python3
"""int_table.py (plan 4.2, candidate 2): the team's 13 integer kernels on RTL.
Columns: clang scalar on starbug_scalar (3.5), the reference starbug build (candidate 3
'fixpoint', runner default otherwise), and the variants in LOGDIR (run_bench.sh logs of
runlist_int.txt, build dirs build_<variant>); speedup = clang scalar / cycles (team
run_bench.py definition); checksum compared with clang scalar.
Usage: int_table.py LOGDIR VARIANT..."""
import glob, math, os, re, sys
WS = os.environ["STARBUG_WS"]
RE = re.compile(r"STARBUG_BENCH\s+name=(\S+)\s+cycles=(\d+)\s+instret=(\d+)\s+checksum=([0-9a-fA-F]+)")
def get(path):
    m = RE.search(open(path, errors="replace").read())
    return (int(m.group(2)), m.group(4).lower()) if m else None
base, ref = {}, {}
for p in glob.glob(f"{WS}/build/experiments/2026-11-28-validation-gaps/verilator_int/starbug_scalar__build__baseline__*.log"):
    base[p.rsplit("__", 1)[1][:-4]] = get(p)
for p in glob.glob(f"{WS}/build/experiments/2026-11-28-branch-fixpoint/rtl_int/starbug__*.log"):
    ref[p.rsplit("__", 1)[1][:-4]] = get(p)
d, vs = sys.argv[1], sys.argv[2:]
var = {v: {} for v in vs}
for v in vs:
    for p in glob.glob(f"{d}/starbug__build_{v}__starbug__*.log"):
        var[v][p.rsplit("__", 1)[1][:-4]] = get(p)
print("| kernel | clang scalar | ref (fixpoint) | " + " | ".join(f"{v} (×ref)" for v in vs) + " | checksums = scalar |")
print("|---|---:|---:|" + "---:|" * len(vs) + "---|")
g = {k: [] for k in ["ref"] + vs}
for k in sorted(base):
    b, r = base[k], ref[k]
    cells, ok = [], r[1] == b[1]
    for v in vs:
        c = var[v][k]; ok &= c is not None and c[1] == b[1]
        cells.append(f"{c[0]:,} ({c[0]/r[0]:.4f})"); g[v].append(b[0] / c[0])
    g["ref"].append(b[0] / r[0])
    print(f"| `{k}` | {b[0]:,} | {r[0]:,} | " + " | ".join(cells) + f" | {'yes' if ok else 'NO'} |")
gm = lambda xs: math.exp(sum(map(math.log, xs)) / len(xs))
print(f"| **speedup geomean (13)** | | {gm(g['ref']):.3f} | " + " | ".join(f"{gm(g[v]):.3f}" for v in vs) + " | |")
