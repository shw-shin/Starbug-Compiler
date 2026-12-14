#!/usr/bin/env python3
"""tables.py (plan 4.4): phase-4 performance tables from data/*.tsv (collect.py, size.py).
Speedup definitions as in phases 2-3:
  team method  = GCC scalar cycles on rv32gc / cycles on starbug (2.6/2.7; team's headline)
  same core    = GCC scalar cycles on starbug / cycles            (2.9)
  vs clang     = clang scalar cycles on starbug / cycles          (3.5)
  integer      = clang scalar on starbug_scalar / cycles          (team run_bench.py)
Usage: tables.py  -> markdown on stdout"""
import csv, math, os
D = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "data")
gm = lambda xs: math.exp(sum(map(math.log, xs)) / len(xs))
HEAD = {"biquad_cascade_df2T_f32_sos3_n128", "dct4_512_f32", "fir_f32_taps256_n128", "lms_f32_taps256_n128", "rfft512_f32"}
SHORT = lambda n: n.replace("biquad_cascade_df2T_f32_sos3_", "biquad_").replace("_f32_taps256", "").replace("_f32", "")
c = {}
for r in csv.DictReader(open(f"{D}/cmsis_cycles.tsv"), delimiter="\t"):
    c.setdefault(r["bench"], {})[r["step"]] = r
cy = lambda b, s: int(c[b][s]["CCNT"])
benches = sorted(c)
STEPS = [("base", "LLVM baseline (2.9: team Makefile + predict off)"), ("fix", "+ branch fixpoint (candidate 3)"),
         ("ia4", "+ scalar interleave 4 (candidate 2)"), ("final", "+ packetizer look-ahead 4 (candidate 6) = **final**"),
         ("hand", "hand-scheduled (team)")]
print("## CMSIS-DSP: geomean speedups by step\n")
print("| Build | team method (5) | team method (10) | same core (5) | same core (10) | vs clang scalar (5) | vs clang scalar (10) | LLVM / hand (5) | LLVM / hand (10) |")
print("|---|---:|---:|---:|---:|---:|---:|---:|---:|")
for s, label in STEPS:
    cells = []
    for num in ("gcc_rv32gc", "gcc", "clang", "hand"):
        for k in ("5", "10"):
            bs = [b for b in benches if k == "10" or b in HEAD]
            if num == "hand" and s == "hand": cells.append("1.000"); continue
            v = gm([cy(b, num) / cy(b, s) for b in bs])
            cells.append(f"**{v:.3f}**" if s == "final" else f"{v:.3f}")
    print(f"| {label} | " + " | ".join(cells) + " |")
print("\n## CMSIS-DSP: per benchmark (RTL cycles, starbug core)\n")
print("| Benchmark | GCC scalar (rv32gc) | clang scalar | hand | baseline | final | final / baseline | team speedup baseline → final | hand / final | result, SNR (baseline → final) |")
print("|---|---:|---:|---:|---:|---:|---:|---:|---:|---|")
for b in benches:
    g, cl, h, b0, f = cy(b, "gcc_rv32gc"), cy(b, "clang"), cy(b, "hand"), cy(b, "base"), cy(b, "final")
    r0, r1 = c[b]["base"], c[b]["final"]
    snr = lambda r: ("exact" if r["SNR"] == "2147483647" else r["SNR"])
    res = f"{r1['result'].replace('TEST ', '')}, {snr(r0)} → {snr(r1)}" if r0["result"] == r1["result"] else f"{r0['result']} → {r1['result']}"
    print(f"| `{SHORT(b)}`{' (5)' if b in HEAD else ''} | {g:,} | {cl:,} | {h:,} | {b0:,} | {f:,} | {f/b0:.3f} | {g/b0:.3f} → {g/f:.3f} | {h/f:.3f} | {res} |")
ic = {}
for r in csv.DictReader(open(f"{D}/int_cycles.tsv"), delimiter="\t"):
    ic.setdefault(r["kernel"], {})[r["step"]] = (int(r["cycles"]), r["checksum"])
print("\n## Integer kernels (team runner; clang scalar on starbug_scalar)\n")
print("| Kernel | clang scalar | baseline (3.5 runner default) | + fixpoint | + interleave 4 | final | final / baseline | speedup baseline → final | checksum = scalar |")
print("|---|---:|---:|---:|---:|---:|---:|---:|---|")
g = {s: [] for s in ("base", "fix", "ia4", "final")}
for k in sorted(ic):
    r = ic[k]; cl = r["clang"][0]
    ok = all(r[s][1] == r["clang"][1] for s in g)
    for s in g: g[s].append(cl / r[s][0])
    print(f"| `{k}` | {cl:,} | {r['base'][0]:,} | {r['fix'][0]:,} | {r['ia4'][0]:,} | {r['final'][0]:,} | {r['final'][0]/r['base'][0]:.3f} | {cl/r['base'][0]:.3f} → {cl/r['final'][0]:.3f} | {'yes (all steps)' if ok else 'NO'} |")
print(f"| **geomean (13)** | | {gm(g['base']):.3f} | {gm(g['fix']):.3f} | {gm(g['ia4']):.3f} | **{gm(g['final']):.3f}** | | | |")
if os.path.exists(f"{D}/code_size.tsv"):
    print("\n## Code size (bytes)\n")
    print("| Set | what | baseline | final | final / baseline |")
    print("|---|---|---:|---:|---:|")
    for r in csv.DictReader(open(f"{D}/code_size.tsv"), delimiter="\t"):
        print(f"| {r['set']} | {r['what']} | {int(r['base']):,} | {int(r['final']):,} | {int(r['final'])/int(r['base']):.3f} |")
