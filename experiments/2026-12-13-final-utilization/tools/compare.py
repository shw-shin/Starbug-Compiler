#!/usr/bin/env python3
"""Issue-slot use of the dominant function: hand (2.9), LLVM baseline (2.9), final (this experiment).

ILP = payload / issue cycles (bundle = 1 cycle, hint not counted; team definition, 02-results §4).
coverage = % of payload issued inside bundles.
effective ILP = payload / (issue cycles - declined executions + declined slots): line-crossing
bundles counted as scalar, as the RTL fetch unit runs them (2.9 table D2).
Hand profiles come from 2.9 (pinned checker tools); the phase-4 checker rule changes how a few
hand-scheduled bundles with lane-0 branches are parsed. LLVM baseline profiles are identical
under both tool versions (checked 2026-12-13).
Usage: compare.py > results.md
"""
import json, math, os
EXP = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
OLD = os.path.join(os.path.dirname(EXP), "2026-11-28-coverage-ilp", "profiles")
SRC = {"hand": os.path.join(OLD, "hand"), "baseline": os.path.join(OLD, "baseline"),
       "final": os.path.join(EXP, "profiles", "final")}
BENCH = [("biquad_cascade_df2T_f32_sos3_n1", "biquad_n1", "arm_biquad_cascade_df2T_f32"),
         ("biquad_cascade_df2T_f32_sos3_n128", "biquad_n128", "arm_biquad_cascade_df2T_f32"),
         ("dct4_512_f32", "dct4_512", "arm_dct4_f32"), ("dct4_2048_f32", "dct4_2048", "arm_dct4_f32"),
         ("fir_f32_taps256_n1", "fir_n1", "arm_fir_f32"), ("fir_f32_taps256_n128", "fir_n128", "arm_fir_f32"),
         ("lms_f32_taps256_n1", "lms_n1", "arm_lms_f32"), ("lms_f32_taps256_n128", "lms_n128", "arm_lms_f32"),
         ("rfft512_f32", "rfft512", "arm_radix8_butterfly_f32"),
         ("rfft2048_f32", "rfft2048", "arm_radix8_butterfly_f32")]
HEAD5 = {"fir_n128", "biquad_n128", "lms_n128", "dct4_512", "rfft512"}

def load(build, d, kind):
    with open(os.path.join(SRC[build], f"{d}.{kind}.json")) as f:
        return json.load(f)["by_function"]

def stats(build, d, fn):
    r = load(build, d, "profile").get(fn)
    s = load(build, d, "straddle").get(fn, {"declined": 0, "declined_slots": 0})
    if not r:
        return None
    ilp = r["payload"] / r["issue_cycles"]
    cov = 100.0 * r["bundled"] / r["payload"]
    eff = r["payload"] / (r["issue_cycles"] - s["declined"] + s["declined_slots"])
    return ilp, cov, eff

def gm(xs):
    return math.exp(sum(map(math.log, xs)) / len(xs))

B = ["hand", "baseline", "final"]
print("# Issue-slot use of the dominant function (Spike)\n")
print("| benchmark | function | " + " | ".join(f"{b} ILP | {b} eff. ILP | {b} cov%" for b in B) + " |")
print("|---|---|" + "---:|" * 9)
acc = {(b, k): {"5": [], "10": []} for b in B for k in range(3)}
for d, s, fn in BENCH:
    cells = []
    for b in B:
        st = stats(b, d, fn)
        cells += [f"{st[0]:.3f}", f"{st[2]:.3f}", f"{st[1]:.1f}"]
        for k in range(3):
            acc[(b, k)]["10"].append(st[k])
            if s in HEAD5:
                acc[(b, k)]["5"].append(st[k])
    print(f"| `{s}` | `{fn}` | " + " | ".join(cells) + " |")
for g in ("5", "10"):
    cells = []
    for b in B:
        cells += [f"{gm(acc[(b,0)][g]):.3f}", f"{gm(acc[(b,2)][g]):.3f}",
                  f"{sum(acc[(b,1)][g])/len(acc[(b,1)][g]):.1f}"]
    print(f"| geomean ({g}); cov = mean | | " + " | ".join(cells) + " |")
