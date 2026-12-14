#!/usr/bin/env python3
"""compare_cycles.py (plan 4.2): RTL cycles of a variant vs the 2.9 LLVM baseline and hand-scheduled.
Speedups: team method (GCC scalar on rv32gc / cycles on starbug, 2.6/2.7) and same core
(GCC scalar on starbug, 2.9); hand-scheduled cycles on starbug.
Usage: compare_cycles.py VARIANT_SUMMARY.tsv [LABEL]  -> markdown table on stdout
"""
import csv, math, os, sys
WS = os.environ["STARBUG_WS"]
def load(p):
    return {r["elf"]: r for r in csv.DictReader(open(p), delimiter="\t") if r["config"] == "starbug"}
def load_cfg(p, cfg):
    return {r["elf"]: r for r in csv.DictReader(open(p), delimiter="\t") if r["config"] == cfg}
emb = load(f"{WS}/experiments/2026-11-28-embench/verilator/summary.tsv")
team = load_cfg(f"{WS}/experiments/2026-11-28-embench/verilator/summary.tsv", "rv32gc")
base = load(f"{WS}/experiments/2026-11-28-coverage-ilp/verilator/summary.tsv")
var = load(sys.argv[1]); label = sys.argv[2] if len(sys.argv) > 2 else "variant"
HEAD = {"biquad_cascade_df2T_f32_sos3_n128", "dct4_512_f32", "fir_f32_taps256_n128", "lms_f32_taps256_n128", "rfft512_f32"}
gm = lambda xs: math.exp(sum(map(math.log, xs)) / len(xs))
rows, s = [], {k: {"b": [], "v": [], "tb": [], "tv": [], "vb": [], "vh": []} for k in ("5", "10")}
print(f"| benchmark | GCC scalar rv32gc | GCC scalar starbug | hand | baseline | {label} | {label}/baseline cycles | team speedup baseline | team speedup {label} | same-core baseline | same-core {label} | {label}/hand | result, SNR |")
print("|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---|")
for b in sorted(base):
    n = b[:-len("_starbug")]
    t = int(team[f"{n}_scalar_wally"]["CCNT"])
    g = int(emb[f"{n}_scalar_wally"]["CCNT"]); h = int(emb[f"{n}_vliw_wally"]["CCNT"])
    c0 = int(base[b]["CCNT"]); c1 = int(var[b]["CCNT"])
    for k in ("10",) + (("5",) if n in HEAD else ()):
        s[k]["b"].append(g / c0); s[k]["v"].append(g / c1); s[k]["vb"].append(c1 / c0); s[k]["tb"].append(t / c0); s[k]["tv"].append(t / c1); s[k]["vh"].append(h / c1)
    print(f"| `{n}`{' (5)' if n in HEAD else ''} | {t:,} | {g:,} | {h:,} | {c0:,} | {c1:,} | {c1/c0:.4f} | {t/c0:.3f} | {t/c1:.3f} | {g/c0:.3f} | {g/c1:.3f} | {h/c1:.3f} | {var[b]['result']}, {var[b]['SNR']} |")
for k in ("5", "10"):
    print(f"| **geomean ({k})** | | | | | | {gm(s[k]['vb']):.4f} | {gm(s[k]['tb']):.3f} | **{gm(s[k]['tv']):.3f}** | {gm(s[k]['b']):.3f} | **{gm(s[k]['v']):.3f}** | {gm(s[k]['vh']):.3f} | |")
