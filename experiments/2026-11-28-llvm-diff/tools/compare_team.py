#!/usr/bin/env python3
"""Compare our LLVM A/B variants with the team's numbers (plan 2.7).

Usage: compare_team.py <variants summary.tsv> <default-build summary.tsv (2026-11-28-embench)>
Team numbers: starbug-llvm docs/paper/02-results.md §1 (V2 layout on/off), §2.1 (-mno-relax
on/off), §3 (V1 = before the layout pass; equal to V2 'layout off' where both exist).
"""
import csv, sys
B = ["biquad_cascade_df2T_f32_sos3_n1", "biquad_cascade_df2T_f32_sos3_n128", "dct4_512_f32", "dct4_2048_f32",
     "fir_f32_taps256_n1", "fir_f32_taps256_n128", "lms_f32_taps256_n1", "lms_f32_taps256_n128",
     "rfft512_f32", "rfft2048_f32"]
TEAM = {  # (layout off = V1, layout on V2, norelax off, norelax on)
 "biquad_cascade_df2T_f32_sos3_n1":   (159, None, None, None),
 "biquad_cascade_df2T_f32_sos3_n128": (3279, 3134, 3213, 3115),
 "dct4_512_f32":                      (55179, 54972, 54601, 54161),
 "dct4_2048_f32":                     (242222, None, None, None),
 "fir_f32_taps256_n1":                (2235, None, None, None),
 "fir_f32_taps256_n128":              (126983, 126546, 134774, 126567),
 "lms_f32_taps256_n1":                (3984, None, None, None),
 "lms_f32_taps256_n128":              (358752, 345839, 361975, 345841),
 "rfft512_f32":                       (23984, 23775, 24048, 23134),
 "rfft2048_f32":                      (94704, None, None, None),
}
ours = {}
for r in csv.DictReader(open(sys.argv[1]), delimiter="\t"):
    v, _, b = r["elf"].split("__")[:3]
    ours[(v, b)] = int(r["CCNT"])
for r in csv.DictReader(open(sys.argv[2]), delimiter="\t"):
    if r["config"] == "starbug" and r["elf"].endswith("_starbug") and not r["elf"].endswith("_empty_starbug"):
        ours[("layout_on", r["elf"][:-len("_starbug")])] = int(r["CCNT"])
cols = [("layout_off", 0, "layout off (team V1)"), ("layout_on", 1, "layout on (team V2)"),
        ("norelax_off", 2, "no-relax, off"), ("norelax_on", 3, "no-relax, on")]
def cell(o, t):
    if t is None: return f"{o:,} (—)"
    return f"{o:,} =" if o == t else f"{o:,} ≠ {t:,} ({(o / t - 1) * 100:+.1f}%)"
print("| benchmark | " + " | ".join(c[2] for c in cols) + " |")
print("|---|" + "---|" * len(cols))
match = {c[0]: [0, 0] for c in cols}
for b in B:
    row = []
    for v, i, _ in cols:
        o, t = ours.get((v, b)), TEAM[b][i]
        row.append(cell(o, t))
        if t is not None:
            match[v][1] += 1; match[v][0] += (o == t)
    print(f"| `{b}` | " + " | ".join(row) + " |")
print()
for v, i, label in cols:
    print(f"{label}: identical {match[v][0]}/{match[v][1]}")
