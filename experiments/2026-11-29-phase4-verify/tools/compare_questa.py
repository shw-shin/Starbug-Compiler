#!/usr/bin/env python3
"""compare_questa.py (plan 4.3): compare server Questa logs of the phase-4 package with the
local Verilator logs of the same ELFs. Per run: TEST PASS/FAIL, CCNT, SNR, and the
integer kernels' STARBUG_BENCH cycles/instret/checksum must be identical.
Usage: compare_questa.py QUESTA_RESULTS_DIR VERILATOR_LOGDIR
  QUESTA_RESULTS_DIR: unpacked results/ (has starbug/<elf>.log and summary.tsv)
  VERILATOR_LOGDIR:   build/experiments/2026-11-29-phase4-verify/rtl (starbug__<elf>.log)
Exit 0 if all runs match and both sides have the same runs."""
import glob, os, re, sys
PAT = {"result": r"TEST (?:PASS|FAIL)", "CCNT": r"CCNT *= *\d+", "SNR": r"SNR *= *-?\d+",
       "bench": r"STARBUG_BENCH\s+name=\S+\s+cycles=\d+\s+instret=\d+\s+checksum=[0-9a-fA-F]+"}
def fields(p):
    t = open(p, errors="replace").read()
    return {k: (re.findall(v, t) or ["-"])[-1] for k, v in PAT.items()}
q = {os.path.basename(p)[:-4]: p for p in glob.glob(os.path.join(sys.argv[1], "starbug", "*.log")) if not p.endswith("compile.log")}
v = {os.path.basename(p)[len("starbug__"):-4]: p for p in glob.glob(os.path.join(sys.argv[2], "starbug__*.log"))}
bad = 0; ident = 0
for n in sorted(set(q) | set(v)):
    if n not in q or n not in v:
        print(f"{n}: only in {'Questa' if n in q else 'Verilator'}"); bad += 1; continue
    a, b = fields(q[n]), fields(v[n])
    same = a == b; bad += not same; ident += same
    print(f"{n:45s} {'same' if same else 'DIFFER'}  " + "  ".join(f"{k}={a[k]}" + ("" if a[k] == b[k] else f" (V: {b[k]})") for k in PAT if a[k] != "-" or b[k] != "-"))
print(f"Questa = Verilator: {ident}/{len(set(q) | set(v))} runs identical")
sys.exit(1 if bad else 0)
