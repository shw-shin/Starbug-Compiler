#!/usr/bin/env python3
"""int_table.py (plan 3.5): table of the team's 13 integer kernels on RTL.

Reads the STARBUG_BENCH lines (bench/common/bench.h) from the run_bench.sh logs of
runlist_int.txt and prints, per kernel: baseline (clang scalar on starbug_scalar),
starbug (pinned default on starbug), compat (same starbug ELF on starbug_scalar), and the
layout-off starbug build on starbug; speedups as the team's run_bench.py defines them
(baseline/starbug, compat/starbug); and whether all four checksums agree.
Usage: int_table.py LOGDIR
"""
import glob, math, os, re, sys
RE = re.compile(r"STARBUG_BENCH\s+name=(\S+)\s+cycles=(\d+)\s+instret=(\d+)\s+checksum=([0-9a-fA-F]+)")
d = sys.argv[1]
runs = {}
for log in glob.glob(os.path.join(d, "*.log")):
    base = os.path.basename(log)[:-4]
    if "__" not in base:
        continue                       # model build log
    cfg, run = base.split("__", 1)
    m = RE.search(open(log, errors="replace").read())
    parts = run.split("__")            # e.g. build__starbug__fir, build_layout_off__starbug__fir
    k = parts[-1]
    tag = {("build", "baseline", "starbug_scalar"): "base",
           ("build", "starbug", "starbug"): "sb",
           ("build", "starbug", "starbug_scalar"): "compat",
           ("build_layout_off", "starbug", "starbug"): "sb_off"}[(parts[0], parts[1], cfg)]
    runs.setdefault(k, {})[tag] = (int(m.group(2)), m.group(4).lower()) if m else None
print("| kernel | baseline | starbug | compat | starbug, layout off | baseline/starbug | compat/starbug | layout off: baseline/starbug | checksums |")
print("|---|---:|---:|---:|---:|---:|---:|---:|---|")
g = {"sp": [], "vc": [], "off": []}
for k in sorted(runs):
    r = runs[k]
    if any(r.get(t) is None for t in ("base", "sb", "compat", "sb_off")):
        print(f"| `{k}` | missing: {r} |"); continue
    b, s, c, o = (r[t][0] for t in ("base", "sb", "compat", "sb_off"))
    ok = len({r[t][1] for t in r}) == 1
    sp, vc, off = b / s, c / s, b / o
    for key, v in (("sp", sp), ("vc", vc), ("off", off)):
        g[key].append(v)
    print(f"| `{k}` | {b:,} | {s:,} | {c:,} | {o:,} | {sp:.3f} | {vc:.3f} | {off:.3f} | {'equal' if ok else 'DIFFER'} |")
geo = lambda v: math.exp(sum(map(math.log, v)) / len(v))
print(f"| **geomean** | | | | | **{geo(g['sp']):.3f}** | **{geo(g['vc']):.3f}** | **{geo(g['off']):.3f}** | |")
