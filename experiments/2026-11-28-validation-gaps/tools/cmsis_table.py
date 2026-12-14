#!/usr/bin/env python3
"""cmsis_table.py (plan 3.5): CMSIS-DSP speedups with a clang scalar baseline and the
team's compat denominator, all on the starbug core family.

Inputs: GCC scalar on starbug and LLVM baseline on starbug from 2.9
(experiments/2026-11-28-coverage-ilp/results.md, table A); clang scalar on starbug and the
LLVM baseline ELF on starbug_scalar (compat) from this experiment's run_bench.sh summary.
Usage: cmsis_table.py RESULTS_MD SUMMARY_TSV
"""
import math, re, sys
A = {}
for ln in open(sys.argv[1]):
    m = re.match(r"\| `(\w+)` \| ([\d,]+) \| ([\d,]+) \| ([\d,]+) \| ([\d,]+) \| ([\d,]+) \| \*\*([\d,]+)\*\*", ln)
    if m:
        n = lambda s: int(s.replace(",", ""))
        A[m.group(1)] = {"gcc": n(m.group(3)), "llvm": n(m.group(7))}
name = {"biquad_cascade_df2T_f32_sos3_n1": "biquad_n1", "biquad_cascade_df2T_f32_sos3_n128": "biquad_n128",
        "dct4_512_f32": "dct4_512", "dct4_2048_f32": "dct4_2048", "fir_f32_taps256_n1": "fir_n1",
        "fir_f32_taps256_n128": "fir_n128", "lms_f32_taps256_n1": "lms_n1", "lms_f32_taps256_n128": "lms_n128",
        "rfft512_f32": "rfft512", "rfft2048_f32": "rfft2048"}
for ln in list(open(sys.argv[2]))[1:]:
    cfg, elf, rc, wall, res, ccnt = ln.rstrip("\n").split("\t")[:6]
    b = name[elf.split("__")[-1].replace("_starbug", "")]
    A[b]["clang" if "clang_scalar" in elf else "compat"] = int(ccnt)
    A[b]["res_" + ("clang" if "clang_scalar" in elf else "compat")] = res
HEAD = {"fir_n128", "biquad_n128", "lms_n128", "dct4_512", "rfft512"}
print("| benchmark | GCC scalar | clang scalar | LLVM baseline | compat | clang/GCC scalar | baseline vs GCC scalar | baseline vs clang scalar | compat/baseline |")
print("|---|---:|---:|---:|---:|---:|---:|---:|---:|")
cols = {"cg": [], "g": [], "c": [], "m": []}
cols5 = {k: [] for k in cols}
for b in sorted(A):
    r = A[b]
    v = {"cg": r["gcc"] / r["clang"], "g": r["gcc"] / r["llvm"], "c": r["clang"] / r["llvm"], "m": r["compat"] / r["llvm"]}
    for k in cols:
        cols[k].append(v[k]); (cols5[k].append(v[k]) if b in HEAD else None)
    note = "" if r["res_clang"] == "TEST PASS" else f" ({r['res_clang']} clang)"
    print(f"| `{b}`{' (5)' if b in HEAD else ''}{note} | {r['gcc']:,} | {r['clang']:,} | {r['llvm']:,} | {r['compat']:,} | "
          f"{v['cg']:.3f} | {v['g']:.3f} | {v['c']:.3f} | {v['m']:.3f} |")
geo = lambda x: math.exp(sum(map(math.log, x)) / len(x))
for lab, c in (("5 headline", cols5), ("10", cols)):
    print(f"| **geomean ({lab})** | | | | | {geo(c['cg']):.3f} | {geo(c['g']):.3f} | **{geo(c['c']):.3f}** | **{geo(c['m']):.3f}** |")
