#!/usr/bin/env python3
"""tables.py: upper-bound tables from data/ -> stdout (markdown; saved as logs/tables.md).

Inputs: data/bound_a.tsv (run_a.py), data/hpm.tsv (hpm_run.py), data/bound_b.tsv (run_b.py),
experiments/2026-11-29-phase4-perf/data/cmsis_cycles.tsv (RTL CCNT incl. GCC scalar on rv32gc).
  bound (a) of a build = core bound (ublib.bound_a) + that build's D$ and I$ miss cycles (RTL HPM)
  bound (b)            = max(M, ceil((M + F) / 4), R) + D$ miss cycles, each the minimum over
                         the four builds (gcc, hand, base, final)
Speedups use the team method: GCC scalar on rv32gc cycles / cycles."""
import csv, math, os
HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
WS = os.environ.get("STARBUG_WS", os.path.dirname(os.path.dirname(HERE)))
rd = lambda p: list(csv.DictReader(open(p), delimiter="\t"))
A = {(r["bench"], r["build"]): r for r in rd(f"{HERE}/data/bound_a.tsv")}
H = {(r["bench"], r["build"]): r for r in rd(f"{HERE}/data/hpm.tsv")}
Bt = {(r["bench"], r["build"]): r for r in rd(f"{HERE}/data/bound_b.tsv")}
C = {(r["bench"], r["step"]): int(r["CCNT"]) for r in rd(f"{WS}/experiments/2026-11-29-phase4-perf/data/cmsis_cycles.tsv")}
BENCHES = list(dict.fromkeys(k[0] for k in A))
HEAD = ["biquad_cascade_df2T_f32_sos3_n128", "dct4_512_f32", "fir_f32_taps256_n128",
        "lms_f32_taps256_n128", "rfft512_f32"]
BUILDS = ["gcc", "hand", "base", "final"]
short = lambda b: b.replace("_cascade_df2T_f32_sos3", "").replace("_f32_taps256", "").replace("_f32", "")
gm = lambda xs: math.exp(sum(map(math.log, xs)) / len(xs))

dc = lambda b, s: int(H[(b, s)]["D_Cache_Cycles"])
ic = lambda b, s: int(H[(b, s)]["I_Cache_Cycles"])
bound_a = lambda b, s: int(A[(b, s)]["bound_a"]) + dc(b, s) + ic(b, s)


def bound_b_parts(b):
    M = min(int(Bt[(b, s)]["M_data_mem"]) for s in BUILDS)
    F = min(int(Bt[(b, s)]["F_fp"]) for s in BUILDS)
    R = min(int(Bt[(b, s)]["R_chain"]) for s in BUILDS)
    core = max(M, -(-(M + F) // 4), R)
    why = "mem" if core == M else ("width" if core != R else "chain")
    return M, F, R, core, why, min(dc(b, s) for s in BUILDS)


def bound_b(b):
    p = bound_b_parts(b)
    return p[3] + p[5]


for b in BENCHES:                           # sanity: every bound below every measurement
    for s in BUILDS:
        assert int(A[(b, s)]["bound_a"]) <= int(A[(b, s)]["model"]) <= C[(b, s)], (b, s)
        assert bound_b(b) <= bound_a(b, s) <= C[(b, s)], (b, s)
        assert C[(b, s)] == int(H[(b, s)]["CCNT"]), (b, s)

sc = lambda b: C[(b, "gcc_rv32gc")]
sp = lambda b, x: sc(b) / x

print("## 1. Cycles: measured and bounds\n")
print("| benchmark | hand | base | **final** | bound (a) final | bound (b) | (b) binding | final / (a) | final / (b) |")
print("| --- | ---: | ---: | ---: | ---: | ---: | --- | ---: | ---: |")
for b in BENCHES:
    p = bound_b_parts(b)
    f = C[(b, "final")]
    print(f"| {short(b)}{' (5)' if b in HEAD else ''} | {C[(b,'hand')]:,} | {C[(b,'base')]:,} | **{f:,}** | "
          f"{bound_a(b,'final'):,} | {bound_b(b):,} | {p[4]} | {f/bound_a(b,'final'):.2f} | {f/bound_b(b):.2f} |")

print("\n## 2. Team-method speedups (GCC scalar on rv32gc / cycles), geomeans\n")
print("| set | base | hand | **final** | bound (a) of final | bound (b) | final's share of the reachable gain: (a) | (b) |")
print("| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |")
for name, S in (("5 headline", HEAD), ("all 10", BENCHES)):
    g = {k: gm([sp(b, C[(b, k)]) for b in S]) for k in ("base", "hand", "final")}
    ga = gm([sp(b, bound_a(b, "final")) for b in S]); gb = gm([sp(b, bound_b(b)) for b in S])
    print(f"| {name} | {g['base']:.3f} | {g['hand']:.3f} | **{g['final']:.3f}** | {ga:.3f} | {gb:.3f} | "
          f"{(g['final']-1)/(ga-1):.0%} | {(g['final']-1)/(gb-1):.0%} |")
print("\nShare of the reachable gain = (final speedup - 1) / (bound speedup - 1), on the geomeans.")

print("\n## 3. Per benchmark speedups\n")
print("| benchmark | base | hand | final | (a) final | (a) hand | (a) base | (b) |")
print("| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |")
for b in BENCHES:
    print(f"| {short(b)} | {sp(b,C[(b,'base')]):.2f} | {sp(b,C[(b,'hand')]):.2f} | {sp(b,C[(b,'final')]):.2f} | "
          f"{sp(b,bound_a(b,'final')):.2f} | {sp(b,bound_a(b,'hand')):.2f} | {sp(b,bound_a(b,'base')):.2f} | {sp(b,bound_b(b)):.2f} |")

print("\n## 4. Where the final build's cycles go (cycles; sums to the RTL count)\n")
print("| benchmark | (b) core | D$ misses (min) | code overhead (a)-(b) | D$ extra | I$ misses | schedule: model - (a) | not modelled | RTL |")
print("| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |")
for b in BENCHES:
    p = bound_b_parts(b); a = A[(b, "final")]
    core_a, model, rtl = int(a["bound_a"]), int(a["model"]), C[(b, "final")]
    parts = [p[3], p[5], core_a - p[3], dc(b, "final") - p[5], ic(b, "final"),
             model - core_a, rtl - model - dc(b, "final") - ic(b, "final")]
    assert sum(parts) == rtl
    print(f"| {short(b)} | " + " | ".join(f"{x:,}" for x in parts) + f" | {rtl:,} |")

print("\n## 5. Bound (a) of the final build by binding term (cycles)\n")
print("| benchmark | lane 0 (memory) | width | dependence | control | total |")
print("| --- | ---: | ---: | ---: | ---: | ---: |")
for b in BENCHES:
    a = A[(b, "final")]
    print(f"| {short(b)} | {int(a['a_lane0']):,} | {int(a['a_width']):,} | {int(a['a_dep']):,} | "
          f"{int(a['a_control']):,} | {int(a['bound_a']):,} |")

print("\n## 6. Bound (b) ingredients (minimum over gcc, hand, base, final)\n")
print("| benchmark | M data mem ops | F FP ops | ceil((M+F)/4) | R chain | binding | final: data mem / stack mem / FP / other ops |")
print("| --- | ---: | ---: | ---: | ---: | --- | --- |")
for b in BENCHES:
    M, F, R, core, why, _ = bound_b_parts(b)
    a, bt = A[(b, "final")], Bt[(b, "final")]
    other = int(a["instr"]) - int(a["hint"]) - int(bt["M_data_mem"]) - int(bt["stack_mem"]) - int(bt["F_fp"])
    print(f"| {short(b)} | {M:,} | {F:,} | {-(-(M+F)//4):,} | {R:,} | {why} | "
          f"{int(bt['M_data_mem']):,} / {int(bt['stack_mem']):,} / {int(bt['F_fp']):,} / {other:,} |")

print("\n## 7. Model check: issue model + RTL miss cycles vs RTL\n")
print("| benchmark | " + " | ".join(BUILDS) + " |")
print("| --- |" + " ---: |" * len(BUILDS))
for b in BENCHES:
    cells = []
    for s in BUILDS:
        m = int(A[(b, s)]["model"]) + dc(b, s) + ic(b, s)
        cells.append(f"{(m - C[(b, s)]) / C[(b, s)] * 100:+.1f}%")
    print(f"| {short(b)} | " + " | ".join(cells) + " |")
