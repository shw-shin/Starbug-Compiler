#!/usr/bin/env python3
"""Compare Questa (server) and Verilator (local) runs of the same ELFs (plan 2.8).

Usage: compare_questa.py <questa summary.tsv> <verilator summary.tsv>

Joins on (config, elf). For each run: CCNT, TEST PASS/FAIL and SNR must be identical.
End time: Questa prints ns, Verilator prints whole us of the same (untimescaled) units
read as ps, so V == round(Q / 1e6) is expected when both are present (see 1.10).
Verilator prints ns instead of us for runs shorter than 1 us (end_us is then "-" in the
summary); for those the time is read from the run's log next to the Verilator summary
(<config>__<elf>.log, "$finish at Nns") and V == round(Q / 1e3) is checked.
Exit code 0 if everything matches and both sides have the same set of runs.
"""
import csv
import glob
import os
import re
import sys


def verilator_end_ns(vdir, config, elf):
    """'$finish at Nns' from the Verilator log, or None."""
    p = os.path.join(vdir, f"{config}__{elf}.log")
    if not os.path.exists(p):  # run_bench.sh names runs <dir>__<elf> since plan 2.7
        p = (glob.glob(os.path.join(vdir, f"{config}__*__{elf}.log")) or [p])[0]
    try:
        with open(p, errors="replace") as f:
            m = re.search(r"\$finish at (\d+)ns", f.read())
    except OSError:
        return None
    return int(m.group(1)) if m else None


def load(path, end_col):
    rows = {}
    with open(path) as f:
        for r in csv.DictReader(f, delimiter="\t"):
            rows[(r["config"], r["elf"].split("__")[-1])] = (r["result"], r["CCNT"], r["SNR"], r.get(end_col, "-"))
    return rows


def main():
    q = load(sys.argv[1], "end_ns")
    v = load(sys.argv[2], "end_us")
    ok = True
    only_q, only_v = sorted(set(q) - set(v)), sorted(set(v) - set(q))
    if only_q or only_v:
        ok = False
        print(f"runs only in Questa: {only_q}\nruns only in Verilator: {only_v}")
    print(f"{'config':8} {'elf':48} {'CCNT Q':>8} {'CCNT V':>8} {'res':>4} {'SNR':>4} {'end':>4}")
    n_same = 0
    for key in sorted(set(q) & set(v)):
        (rq, cq, sq, eq), (rv, cv, sv, ev) = q[key], v[key]
        same_c, same_r, same_s = cq == cv, rq == rv, sq == sv
        if eq not in ("-", "") and ev not in ("-", ""):
            same_e = int(ev) == round(int(eq) / 1e6)
            e = "ok" if same_e else "NO"
        else:
            ns = verilator_end_ns(os.path.dirname(sys.argv[2]), *key) if eq not in ("-", "") else None
            if ns is not None:
                same_e = ns == round(int(eq) / 1e3)
                e = "ok" if same_e else "NO"
            else:
                same_e, e = True, "n/a"
        row_ok = same_c and same_r and same_s and same_e
        ok &= row_ok
        n_same += row_ok
        print(f"{key[0]:8} {key[1]:48} {cq:>8} {cv:>8} {'ok' if same_r else 'NO':>4} "
              f"{'ok' if same_s else 'NO':>4} {e:>4}{'' if row_ok else '   <-- DIFFERENT'}")
    print(f"\n{n_same}/{len(set(q) & set(v))} runs identical (CCNT, result, SNR, end time)")
    print("OVERALL:", "Questa = Verilator" if ok else "DIFFERENCES FOUND")
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
