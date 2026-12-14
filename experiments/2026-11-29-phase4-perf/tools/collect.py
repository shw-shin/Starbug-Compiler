#!/usr/bin/env python3
"""collect.py (plan 4.4): gather the RTL results needed for the phase-4 performance tables
into two small TSVs in data/ (so the tables do not depend on build/, which is not in git).
CMSIS steps (starbug core unless noted):
  gcc_rv32gc   GCC scalar on rv32gc (team method numerator, 2.6)      embench summary
  gcc          GCC scalar on starbug (same-core numerator, 2.9)        embench summary
  clang        clang scalar on starbug (3.5)                           build: validation-gaps
  hand         hand-scheduled on starbug (2.6)                         embench summary
  base         LLVM baseline, predict off (2.9)                        coverage-ilp summary
  fix          + branch fixpoint (candidate 3)                         build: branch-fixpoint
  ia4          + scalar interleave 4 (candidate 2)                     build: alias-versioning
  final        + packetizer look-ahead 4 (candidate 6) = final (4.3)   phase4-verify log
Integer steps: clang (3.5, starbug_scalar), base (3.5 runner default), fix, ia4, final.
Usage: source scripts/env.sh; collect.py   -> data/cmsis_cycles.tsv, data/int_cycles.tsv"""
import csv, glob, os, re
WS = os.environ["STARBUG_WS"]; B = f"{WS}/build/experiments"; X = f"{WS}/experiments"
OUT = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "data")
rows = lambda p: list(csv.DictReader(open(p), delimiter="\t"))
cm = []
def add(step, name, r):
    cm.append((name, step, r["CCNT"], r["result"], r["SNR"]))
for r in rows(f"{X}/2026-11-28-embench/verilator/summary.tsv"):
    e = r["elf"]
    if e.endswith("_scalar_wally"): add("gcc_rv32gc" if r["config"] == "rv32gc" else "gcc", e[:-13], r)
    elif e.endswith("_vliw_wally") and r["config"] == "starbug": add("hand", e[:-11], r)
for r in rows(f"{B}/2026-11-28-validation-gaps/verilator_cmsis/summary.tsv"):
    if r["config"] == "starbug" and "__clang_scalar__" in r["elf"]:   # (other rows: compat runs)
        add("clang", r["elf"].split("__")[-1][:-8], r)
for step, p, pre in (("base", f"{X}/2026-11-28-coverage-ilp/verilator/summary.tsv", None),
                     ("fix", f"{B}/2026-11-28-branch-fixpoint/rtl/summary.tsv", None),
                     ("ia4", f"{B}/2026-11-28-alias-versioning/rtl_ia/summary.tsv", "ia4__"),
                     ("final", f"{X}/2026-11-29-phase4-verify/logs/rtl_summary.tsv", None)):
    for r in rows(p):
        if pre and not r["elf"].startswith(pre): continue
        n = r["elf"].split("__")[-1]
        if n.endswith("_starbug") and "alias_test" not in n: add(step, n[:-8], r)
with open(f"{OUT}/cmsis_cycles.tsv", "w") as f:
    f.write("bench\tstep\tCCNT\tresult\tSNR\n")
    for t in sorted(cm): f.write("\t".join(t) + "\n")
RE = re.compile(r"STARBUG_BENCH\s+name=(\S+)\s+cycles=(\d+)\s+instret=(\d+)\s+checksum=([0-9a-fA-F]+)")
it = []
for step, pat in (("clang", f"{B}/2026-11-28-validation-gaps/verilator_int/starbug_scalar__build__baseline__*.log"),
                  ("base", f"{B}/2026-11-28-validation-gaps/verilator_int/starbug__build__starbug__*.log"),
                  ("fix", f"{B}/2026-11-28-branch-fixpoint/rtl_int/starbug__*.log"),
                  ("ia4", f"{B}/2026-11-28-alias-versioning/rtl_int/starbug__build_ia4__starbug__*.log"),
                  ("final", f"{B}/2026-11-29-phase4-verify/rtl/starbug__*.log")):
    for p in glob.glob(pat):
        m = RE.search(open(p, errors="replace").read())
        if m: it.append((m.group(1), step, m.group(2), m.group(4).lower()))
with open(f"{OUT}/int_cycles.tsv", "w") as f:
    f.write("kernel\tstep\tcycles\tchecksum\n")
    for t in sorted(it): f.write("\t".join(t) + "\n")
print(f"cmsis rows {len(cm)}, integer rows {len(it)}")
