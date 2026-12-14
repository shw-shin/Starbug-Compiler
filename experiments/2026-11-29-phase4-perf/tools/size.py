#!/usr/bin/env python3
"""size.py (plan 4.4): code size of the baseline and final builds -> data/code_size.tsv.
'text' = sum of the ELF's .text* sections (riscv64-unknown-elf-size -A); for CMSIS also
'kernel functions' = summed st_size of the benchmark's arm_* functions (nm -S), geomean
ratio reported over the set. Baseline = 2.9 CMSIS / 3.5 integer builds; final = 4.3 builds.
Usage: source scripts/env.sh; size.py"""
import glob, math, os, re, subprocess
WS = os.environ["STARBUG_WS"]; B = f"{WS}/build/experiments"
OUT = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "data")
def text(e):
    out = subprocess.run(["riscv64-unknown-elf-size", "-A", e], capture_output=True, text=True).stdout
    return sum(int(l.split()[1]) for l in out.splitlines() if l.startswith(".text"))
def kern(e):
    out = subprocess.run(["riscv64-unknown-elf-nm", "-S", e], capture_output=True, text=True).stdout
    return sum(int(p[1], 16) for p in (l.split() for l in out.splitlines()) if len(p) == 4 and p[2] in "tT" and p[3].startswith("arm_"))
rows = []
def pair(set_, bglob, fdir, key):
    tb = tf = kb = kf = 0; rt, rk = [], []
    for b in sorted(glob.glob(bglob)):
        f = os.path.join(fdir, key(b))
        a, c = text(b), text(f); tb += a; tf += c; rt.append(c / a)
        if set_ == "CMSIS (10)":
            x, y = kern(b), kern(f); kb += x; kf += y; rk.append(y / x)
    rows.append((set_, f"whole .text, sum (geomean of ratios {math.exp(sum(map(math.log, rt))/len(rt)):.3f})", tb, tf))
    if rk:
        rows.append((set_, f"arm_* functions, sum (geomean of ratios {math.exp(sum(map(math.log, rk))/len(rk)):.3f})", kb, kf))
pair("CMSIS (10)", f"{B}/2026-11-28-coverage-ilp/predict_off/embench_starbug/*/*_starbug.elf",
     f"{B}/2026-11-29-phase4-verify/cmsis/embench_starbug", lambda b: os.path.join(*b.split("/")[-2:]))
pair("integer (13)", f"{B}/2026-11-28-validation-gaps/team/bench/build/starbug/*.elf",
     f"{B}/2026-11-29-phase4-verify/int/bench/build/starbug", os.path.basename)
with open(f"{OUT}/code_size.tsv", "w") as fh:
    fh.write("set\twhat\tbase\tfinal\n")
    for r in rows: fh.write("\t".join(map(str, r)) + "\n")
for r in rows: print(r)
