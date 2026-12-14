#!/usr/bin/env python3
"""Compare Questa results (variants A, B) with the local Verilator baseline (V).

Usage: compare.py <questa results dir> <verilator-baseline dir>

For every (config, ELF) it extracts the program's result lines
  - probe lines:   "... got=[0x]... expected=[0x]... PASS|FAIL", "summary: N/M failed",
                   bundle_gap_probe "cycles(N1)=... cycles(N2)=... per_iter_x100=..."
  - kernel lines:  "KWRAP <kernel> call=... cycles=... instret=... sum_cycles=... checksum=..."
(Questa prefixes transcript lines with "# "; that is removed), and checks that A, B and V
give identical lists. It also compares the end time (A vs B exactly; V, printed rounded in
us because Verilator reads the untimescaled units as ps, against A / 1e6) and the debug
"STARBUGDBG D" lines of forwarding_probe (A, B, V).
Exit code 0 if everything matches.
"""
import gzip
import os
import re
import sys

RESULT_RE = re.compile(r"(got=(0x)?[0-9a-f]+ expected=(0x)?[0-9a-f]+ (PASS|FAIL)|summary: \d+/\d+ failed|"
                       r"cycles\(N1\)=|KWRAP )")
TIME_RE = re.compile(r"Time: (\d+) ns")
VTIME_RE = re.compile(r"\$finish at (\d+)us")


def result_lines(path):
    out = []
    with open(path, errors="replace") as f:
        for line in f:
            line = line.rstrip("\n")
            if line.startswith("# "):
                line = line[2:]
            if RESULT_RE.search(line):
                # drop console text glued in front (e.g. "UART Initialized")
                m = re.search(r"(KWRAP .*|\S+\s+got=.*|summary: .*|\S+\s+cycles\(N1\)=.*)", line)
                out.append(m.group(1).strip() if m else line.strip())
    return out


def end_time(path):
    t = None
    with open(path, errors="replace") as f:
        for line in f:
            m = TIME_RE.search(line)
            if m:
                t = int(m.group(1))
    return t


def v_end_us(path):
    """Verilator prints the end time rounded to whole us; the testbench has no timescale,
    so Verilator counts the same time units as ps where Questa counts ns."""
    with open(path, errors="replace") as f:
        for line in f:
            m = VTIME_RE.search(line)
            if m:
                return int(m.group(1))
    return None


def d_lines(path):
    if not os.path.exists(path):
        return None
    op = gzip.open if path.endswith(".gz") else open
    with op(path, "rt", errors="replace") as f:
        return [l[l.index("STARBUGDBG"):].rstrip("\n") for l in f if "STARBUGDBG D" in l]


def main():
    q, v = sys.argv[1], sys.argv[2]
    ok = True
    rows = []
    for cfg in ("starbug", "rv32gc"):
        names = sorted(n[:-4] for n in os.listdir(os.path.join(v, cfg))
                       if n.endswith(".log") and not n.endswith("_debug.log") and n != "compile.log")
        for n in names:
            la = result_lines(os.path.join(q, "A", cfg, n + ".log"))
            lb = result_lines(os.path.join(q, "B", cfg, n + ".log"))
            lv = result_lines(os.path.join(v, cfg, n + ".log"))
            ta = end_time(os.path.join(q, "A", cfg, n + ".log"))
            tb = end_time(os.path.join(q, "B", cfg, n + ".log"))
            ab = la == lb
            bv = lb == lv
            tv = v_end_us(os.path.join(v, cfg, n + ".log"))
            tt = ta == tb and ta is not None and tv == round(ta / 1e6)
            ok &= ab and bv and tt and len(la) > 0
            last = la[-1] if la else "<none>"
            rows.append((cfg, n, len(la), ab, bv, ta, tb, tv, tt, last))
            if not (ab and bv):
                for i, (x, y, z) in enumerate(zip(la, lb, lv)):
                    if not (x == y == z):
                        print(f"  DIFF {cfg}/{n} line {i}:\n    A {x}\n    B {y}\n    V {z}")
                        break
                if not (len(la) == len(lb) == len(lv)):
                    print(f"  DIFF {cfg}/{n} line counts A={len(la)} B={len(lb)} V={len(lv)}")
    print("end time: A, B = Questa end time (units shown as ns); V = Verilator end time as printed (us,")
    print("          same time units read as ps, rounded). 'time ok' = A == B and V == round(A / 1e6).")
    print(f"{'config':8} {'ELF':30} {'lines':>5} {'A=B':>4} {'B=V':>4} {'A end':>9} {'B end':>9} {'V us':>4} {'time ok':>7}  last result line")
    for cfg, n, cnt, ab, bv, ta, tb, tv, tt, last in rows:
        print(f"{cfg:8} {n:30} {cnt:5} {'yes' if ab else 'NO':>4} {'yes' if bv else 'NO':>4} "
              f"{ta if ta is not None else '-':>9} {tb if tb is not None else '-':>9} {tv if tv is not None else '-':>4} "
              f"{'yes' if tt else 'NO':>7}  {last[:60]}")

    da = d_lines(os.path.join(q, "A", "starbug", "forwarding_probe_debug.D_lines.txt"))
    db = d_lines(os.path.join(q, "B", "starbug", "forwarding_probe_debug.D_lines.txt"))
    dv = d_lines(os.path.join(v, "starbug", "forwarding_probe_debug.D_lines.txt"))
    same = da == db == dv
    ok &= same
    print(f"\nforwarding_probe debug D lines: A={len(da or [])} B={len(db or [])} V={len(dv or [])} "
          f"identical={'yes' if same else 'NO'}")
    print(f"\nOVERALL: {'all identical' if ok else 'DIFFERENCES FOUND'}")
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
