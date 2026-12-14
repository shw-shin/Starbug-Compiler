#!/usr/bin/env python3
"""Plan 2.9: coverage/ILP (Spike), straddles, RTL cycles and SNR for the fixed LLVM baseline.

Usage: analyze_ilp.py   (run from anywhere; paths are relative to this experiment)
Reads:
  profiles/<build>/<bench>.{profile,straddle}.json        (tools/profile_all.sh)
  verilator/summary.tsv                                    (baseline = predict off, 10 benches)
  ../2026-11-28-embench/verilator/summary.tsv              (scalar, hand, default LLVM; 2.6)
  ../2026-11-28-llvm-diff/verilator/summary.tsv            (V1 = layout pass off; 2.7)
Writes markdown to stdout.

Team reference: starbug-llvm docs/paper/02-results.md §3 (V1 10-bench table) and §4
(issue-slot accounting, dominant function, V1 build).
"""
import csv
import json
import math
import os

EXP = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
EXPS = os.path.dirname(EXP)

BENCH = [  # (directory name, short name, dominant function used by the team in §4)
    ("biquad_cascade_df2T_f32_sos3_n1", "biquad_n1", "arm_biquad_cascade_df2T_f32"),
    ("biquad_cascade_df2T_f32_sos3_n128", "biquad_n128", "arm_biquad_cascade_df2T_f32"),
    ("dct4_512_f32", "dct4_512", "arm_dct4_f32"),
    ("dct4_2048_f32", "dct4_2048", "arm_dct4_f32"),
    ("fir_f32_taps256_n1", "fir_n1", "arm_fir_f32"),
    ("fir_f32_taps256_n128", "fir_n128", "arm_fir_f32"),
    ("lms_f32_taps256_n1", "lms_n1", "arm_lms_f32"),
    ("lms_f32_taps256_n128", "lms_n128", "arm_lms_f32"),
    ("rfft512_f32", "rfft512", "arm_radix8_butterfly_f32"),
    ("rfft2048_f32", "rfft2048", "arm_radix8_butterfly_f32"),
]
HEAD5 = ["fir_n128", "biquad_n128", "lms_n128", "dct4_512", "rfft512"]

# Team §4 (V1): hand ILP, clang ILP, hand cov%, clang cov% of the dominant function
TEAM4 = {
    "biquad_n1": (2.537, 2.074, 94.0, 90.0), "biquad_n128": (2.608, 2.141, 95.6, 93.2),
    "dct4_512": (1.333, 1.109, 43.8, 19.4), "dct4_2048": (1.331, 1.105, 43.7, 18.9),
    "fir_n1": (1.386, 1.304, 51.0, 43.9), "fir_n128": (1.560, 1.423, 67.8, 59.0),
    "lms_n1": (1.381, 1.263, 47.9, 40.0), "lms_n128": (1.462, 1.295, 55.0, 45.2),
    "rfft2048": (2.616, 2.330, 87.3, 82.4), "rfft512": (1.000, 2.316, 0.0, 81.4),
}
BUILDS = ["hand", "v1", "default", "baseline"]
NAMES = {"hand": "hand", "v1": "LLVM V1 (layout off)", "default": "LLVM default (predict on)",
         "baseline": "**LLVM baseline (predict off)**"}


def load_tsv(path):
    """starbug runs keyed by elf name, rv32gc runs by ("rv32gc", elf name)."""
    with open(path) as f:
        return {(r["elf"] if r["config"] == "starbug" else (r["config"], r["elf"])): r
                for r in csv.DictReader(f, delimiter="\t")}


def rtl():
    emb = load_tsv(os.path.join(EXPS, "2026-11-28-embench/verilator/summary.tsv"))
    v1 = load_tsv(os.path.join(EXPS, "2026-11-28-llvm-diff/verilator/summary.tsv"))
    base = load_tsv(os.path.join(EXP, "verilator/summary.tsv"))
    out = {}
    for d, s, _ in BENCH:
        out[s] = {
            "scalar_gc": emb[("rv32gc", f"{d}_scalar_wally")],
            "scalar_sb": emb[f"{d}_scalar_wally"],
            "hand": emb[f"{d}_vliw_wally"],
            "default": emb[f"{d}_starbug"],
            "v1": v1[f"layout_off__embench_starbug__{d}__{d}_starbug"],
            "baseline": base[f"{d}_starbug"],
        }
    return out


def prof(build, d, kind):
    with open(os.path.join(EXP, "profiles", build, f"{d}.{kind}.json")) as f:
        return json.load(f)


def gm(xs):
    return math.exp(sum(math.log(x) for x in xs) / len(xs))


def fn_stats(p, fn):
    r = p["by_function"].get(fn)
    if not r:
        return None
    return r["payload"] / r["issue_cycles"], 100.0 * r["bundled"] / r["payload"]


def mark(ours, team, nd):
    return "=" if round(ours, nd) == team else f"({team})"


def main():
    R = rtl()
    p = []
    ccnt = lambda s, k: int(R[s][k]["CCNT"])

    p.append("### A. RTL cycles and speedups with the fixed baseline (Verilator, `starbug` core)\n")
    p.append("Team method: scalar on `rv32gc`; same core: scalar on `starbug`. "
             "Baseline = layout on, predict off (= team V2 for the five headline benchmarks).\n")
    p.append("| benchmark | scalar rv32gc | scalar starbug | hand | LLVM V1 | LLVM default | **LLVM baseline** "
             "| hand × | baseline × | baseline/hand | baseline × same core | SNR (dB) | result |")
    p.append("|---|" + "---:|" * 11 + "---|")
    rows = {}
    for _, s, _ in BENCH:
        sg, ss, h, b = ccnt(s, "scalar_gc"), ccnt(s, "scalar_sb"), ccnt(s, "hand"), ccnt(s, "baseline")
        rows[s] = (sg / h, sg / b, h / b, ss / b, ss / h)
        p.append(f"| `{s}` | {sg:,} | {ss:,} | {h:,} | {ccnt(s, 'v1'):,} | {ccnt(s, 'default'):,} | **{b:,}** "
                 f"| {sg / h:.3f} | {sg / b:.3f} | {h / b:.3f} | {ss / b:.3f} "
                 f"| {R[s]['baseline']['SNR']} | {R[s]['baseline']['result']} |")
    for label, keys in (("geomean (5 headline)", HEAD5), ("geomean (10)", [s for _, s, _ in BENCH])):
        g = [gm([rows[s][i] for s in keys]) for i in range(5)]
        p.append(f"| **{label}** | | | | | | | **{g[0]:.3f}** | **{g[1]:.3f}** | **{g[2]:.3f}** "
                 f"| **{g[3]:.3f}** | | |")
    p.append("")
    g5 = [gm([rows[s][i] for s in HEAD5]) for i in range(5)]
    g10 = [gm([rows[s][i] for s in (x for _, x, _ in BENCH)]) for i in range(5)]
    p.append(f"Same core, hand: {g5[4]:.3f} (5), {g10[4]:.3f} (10).\n")

    p.append("### B. Dominant function, issue-slot accounting (Spike)\n")
    p.append("ILP = payload instructions / issue cycles (a bundle = 1 cycle, hint not counted); "
             "cov = % of payload issued inside bundles. Team = 02-results §4 (V1 build). "
             "`=` means identical to the team's value at its printed precision.\n")
    p.append("| benchmark | function | hand ILP | hand cov% | V1 ILP | V1 cov% | default ILP | default cov% "
             "| **baseline ILP** | **baseline cov%** |")
    p.append("|---|---|" + "---:|" * 8)
    n_eq = n_all = 0
    for d, s, fn in BENCH:
        t = TEAM4[s]
        cells = []
        for build in BUILDS:
            st = fn_stats(prof(build, d, "profile"), fn)
            if st is None:
                cells += ["–", "–"]
                continue
            ilp, cov = st
            if build in ("hand", "v1"):
                ti, tc = (t[0], t[2]) if build == "hand" else (t[1], t[3])
                mi, mc = mark(ilp, ti, 3), mark(cov, tc, 1)
                n_eq += (mi == "=") + (mc == "=")
                n_all += 2
                cells += [f"{ilp:.3f} {mi}", f"{cov:.1f} {mc}"]
            elif build == "baseline":
                cells += [f"**{ilp:.3f}**", f"**{cov:.1f}**"]
            else:
                cells += [f"{ilp:.3f}", f"{cov:.1f}"]
        p.append(f"| `{s}` | `{fn}` | " + " | ".join(cells) + " |")
    p.append(f"\nHand and V1 against the team's §4: **{n_eq}/{n_all}** values identical.\n")

    p.append("### C. Whole program (Spike)\n")
    p.append("Includes the harness (`printf`, SNR, soft-float helpers), which the hand-scheduled builds "
             "leave scalar; the team warns this flatters the compiler. Shown for completeness.\n")
    p.append("| benchmark | " + " | ".join(f"{b} ILP | {b} cov% | {b} fill%" for b in BUILDS) + " |")
    p.append("|---|" + "---:|" * (3 * len(BUILDS)))
    for d, s, _ in BENCH:
        cells = []
        for build in BUILDS:
            q = prof(build, d, "profile")
            cells += [f"{q['dynamic_ilp']:.3f}",
                      f"{100.0 * q['dynamic_in_bundles'] / q['dynamic_payload']:.1f}",
                      f"{q['slot_fill_pct']:.1f}"]
        p.append(f"| `{s}` | " + " | ".join(cells) + " |")
    p.append("\nfill% = filled lanes / (4 × bundle executions).\n")

    p.append("### D. Line-crossing (straddling) bundles, execution-weighted (Spike + 64 B lines)\n")
    p.append("A straddling bundle is declined by the fetch unit and runs scalar. Spike counts it as "
             "bundled, so the ILP/coverage above slightly overstate what the RTL issues; this table "
             "measures by how much. declined% = declined bundle executions / all bundle executions; "
             "slots% = payload instructions behind declined bundles / all bundled payload.\n")
    p.append("| benchmark | " + " | ".join(f"{b} declined% | {b} slots%" for b in BUILDS)
             + " | baseline hot-fn declined% |")
    p.append("|---|" + "---:|" * (2 * len(BUILDS) + 1))
    for d, s, fn in BENCH:
        cells = []
        for build in BUILDS:
            q = prof(build, d, "straddle")
            cells += [f"{100.0 * q['declined'] / q['bundle_executions']:.1f}" if q["bundle_executions"] else "–",
                      f"{100.0 * q['slots_declined'] / q['slots']:.1f}" if q["slots"] else "–"]
        f = prof("baseline", d, "straddle")["by_function"].get(fn)
        hot = f"{100.0 * f['declined'] / (f['live'] + f['declined']):.1f}" if f and f["live"] + f["declined"] else "–"
        p.append(f"| `{s}` | " + " | ".join(cells) + f" | {hot} |")
    p.append("")

    p.append("#### D2. Dominant function: Spike ILP vs ILP after declined bundles\n")
    p.append("effective ILP = payload / (issue cycles − declined bundle executions + their payload): "
             "declined bundles counted as scalar issue, as the RTL fetch unit runs them. "
             "Hint cycles are left out of both, as in the team's §4.\n")
    p.append("| benchmark | " + " | ".join(f"{b} ILP → effective" for b in BUILDS) + " |")
    p.append("|---|" + "---:|" * len(BUILDS))
    for d, s, fn in BENCH:
        cells = []
        for build in BUILDS:
            r = prof(build, d, "profile")["by_function"].get(fn)
            f = prof(build, d, "straddle")["by_function"].get(fn, {"declined": 0, "declined_slots": 0})
            if not r:
                cells.append("–")
                continue
            eff = r["payload"] / (r["issue_cycles"] - f["declined"] + f["declined_slots"])
            cells.append(f"{r['payload'] / r['issue_cycles']:.3f} → {eff:.3f}")
        p.append(f"| `{s}` | " + " | ".join(cells) + " |")
    p.append("")

    p.append("### E. Correctness (SNR on RTL; threshold per benchmark in the harness)\n")
    p.append("| benchmark | " + " | ".join(["scalar rv32gc", "hand", "V1", "default", "baseline"]) + " |")
    p.append("|---|" + "---|" * 5)
    fails = []
    for _, s, _ in BENCH:
        cells = []
        for k in ("scalar_gc", "hand", "v1", "default", "baseline"):
            r = R[s][k]
            ok = r["result"] == "TEST PASS"
            cells.append(f"{r['SNR']} {'PASS' if ok else '**FAIL**'}")
            if not ok:
                fails.append(f"{s}/{k}")
        p.append(f"| `{s}` | " + " | ".join(cells) + " |")
    p.append(f"\nFAIL: {', '.join(fails) if fails else 'none'}.\n")
    print("\n".join(p))


if __name__ == "__main__":
    main()
