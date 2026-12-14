#!/usr/bin/env python3
"""tune_table.py (plan 4.2, candidate 1): RTL cycles of -mtune variants vs the reference
(LLVM baseline + fixed-point branch sizing = candidate-3 'fix' build, identical code).
Usage: tune_table.py RTL_SUMMARY.tsv VARIANT...  -> markdown on stdout
Speedup columns use the team method (GCC scalar on rv32gc / cycles on starbug, 2.6)."""
import csv, math, os, sys
WS = os.environ["STARBUG_WS"]
rows = lambda p: list(csv.DictReader(open(p), delimiter="\t"))
emb = rows(f"{WS}/experiments/2026-11-28-embench/verilator/summary.tsv")
team = {r["elf"][:-len("_scalar_wally")]: int(r["CCNT"]) for r in emb if r["config"] == "rv32gc" and r["elf"].endswith("_scalar_wally")}
hand = {r["elf"][:-len("_vliw_wally")]: int(r["CCNT"]) for r in emb if r["config"] == "starbug" and r["elf"].endswith("_vliw_wally")}
REFP = os.environ.get("REF_SUMMARY", f"{WS}/build/experiments/2026-11-28-branch-fixpoint/rtl/summary.tsv")
ref = {}
for r in rows(REFP):
    n = r["elf"].split("__")[-1] if "__" in r["elf"] else r["elf"]
    if REFP.endswith("rtl_ia/summary.tsv") and not r["elf"].startswith("ia4__"): continue
    ref[n[:-len("_starbug")]] = r
var = {}
for r in rows(sys.argv[1]):
    v, _, _, n = r["elf"].split("__")[:4]
    var.setdefault(v, {})[n[:-len("_starbug")]] = r
vs = sys.argv[2:]
HEAD = {"biquad_cascade_df2T_f32_sos3_n128", "dct4_512_f32", "fir_f32_taps256_n128", "lms_f32_taps256_n128", "rfft512_f32"}
gm = lambda xs: math.exp(sum(map(math.log, xs)) / len(xs))
print("| benchmark | ref | " + " | ".join(f"{v} (×ref)" for v in vs) + " |")
print("|---|---:|" + "---:|" * len(vs))
sp = {k: {v: [] for v in ["ref"] + vs} for k in ("5", "10")}
bad = []
for n in sorted(ref):
    c0 = int(ref[n]["CCNT"]); cells = []
    for v in vs:
        r = var[v][n]; c = int(r["CCNT"])
        if r["result"] != ref[n]["result"] or r["SNR"] != ref[n]["SNR"]: bad.append((v, n, r["result"], r["SNR"]))
        cells.append(f"{c:,} ({c/c0:.4f})")
    for k in ("10",) + (("5",) if n in HEAD else ()):
        sp[k]["ref"].append(team[n] / c0)
        for v in vs: sp[k][v].append(team[n] / int(var[v][n]["CCNT"]))
    print(f"| `{n}`{' (5)' if n in HEAD else ''} | {c0:,} | " + " | ".join(cells) + " |")
for k in ("5", "10"):
    print(f"| **team speedup geomean ({k})** | {gm(sp[k]['ref']):.3f} | " + " | ".join(f"{gm(sp[k][v]):.3f}" for v in vs) + " |")
print()
print("result/SNR differing from ref:", bad if bad else "none")
