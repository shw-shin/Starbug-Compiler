#!/usr/bin/env python3
"""estimates.py: what-if estimates for the alternatives in notes/limits-and-alternatives.md.
No new builds or RTL runs: the cached window traces of the final build (and the others for
bound (b)) are re-evaluated with changed parameters. These are ESTIMATES, not measurements.

For the final build, per benchmark (cycles):
  rtl            measured (RTL)
  bp_perfect     rtl - (model - model with taken-branch penalty 0)      perfect branch prediction
  no_decline     rtl - (model - model with every bundle accepted)       no line-crossing declines
  no_dmiss       rtl - D$ miss cycles                                   no data-cache misses
  inplace_ideal  rtl - sum over arm_scale/arm_mult/arm_cmplx_mult of (model - bound (a))
                 (dct4 only; the in-place calls reach their own bound (a); optimistic)
  bound_a        bound (a) (as in tables.py)
  bound_a_bp     bound (a) with taken penalty 0
  bound_a_2mem   bound (a) with 2 memory ops per bundle
  bound_a_2mem_bp  both
  bound_b        bound (b) (as in tables.py)
  bound_b_2mem   bound (b) with ceil(M/2) for the memory term
  bound_b_nomiss bound (b) without D$ misses
The unmodelled rest (rtl - model - misses) is kept unchanged in the rtl-based rows.
Writes data/estimates.tsv and prints logs/estimates.md (markdown).
Usage: source scripts/env.sh; python3 tools/estimates.py > logs/estimates.md"""
import io, contextlib, math, os, sys
from concurrent.futures import ProcessPoolExecutor
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import ublib as u
from run_a import ELF, CACHE
with contextlib.redirect_stdout(io.StringIO()):
    import tables as T

INPLACE = ("arm_scale_f32", "arm_mult_f32", "arm_cmplx_mult_cmplx_f32")


def one(b):
    elf = ELF["final"].format(b=b)
    winm = u.trace_window_mem(elf, f"{CACHE}/mem__final__{b}.txt.gz")
    win = [(pc, w) for pc, w, _ in winm]
    f = u.func_of(u.symbols(elf))
    m0, st = u.model(win, f)
    m_bp, _ = u.model(win, taken_pen=0)
    m_acc, _ = u.model(win, accept_all=True)
    a0, acc = u.bound_a(winm, f)
    a_bp, _ = u.bound_a(winm, taken_pen=0)
    a_2m, _ = u.bound_a(winm, lane0_cap=2)
    a_2m_bp, _ = u.bound_a(winm, lane0_cap=2, taken_pen=0)
    inplace = 0
    if b.startswith("dct4"):
        for fn in INPLACE:
            inplace += st[("cyc", fn)] - sum(acc[fn].values())
    return b, m0, m_bp, m_acc, a0, a_bp, a_2m, a_2m_bp, inplace


def main():
    with ProcessPoolExecutor(8) as ex:
        res = list(ex.map(one, T.BENCHES))
    rows = {}
    for b, m0, m_bp, m_acc, a0, a_bp, a_2m, a_2m_bp, inplace in res:
        assert m0 == int(T.A[(b, "final")]["model"]) and a0 == int(T.A[(b, "final")]["bound_a"])
        rtl, dc, ic = T.C[(b, "final")], T.dc(b, "final"), T.ic(b, "final")
        M, F, R, core_b, _, dmin = T.bound_b_parts(b)
        core_b2 = max(-(-M // 2), -(-(M + F) // 4), R)
        rows[b] = dict(rtl=rtl, bp_perfect=rtl - (m0 - m_bp), no_decline=rtl - (m0 - m_acc),
                       no_dmiss=rtl - dc, inplace_ideal=rtl - inplace,
                       bound_a=a0 + dc + ic, bound_a_bp=a_bp + dc + ic, bound_a_2mem=a_2m + dc + ic,
                       bound_a_2mem_bp=a_2m_bp + dc + ic, bound_b=core_b + dmin,
                       bound_b_2mem=core_b2 + dmin, bound_b_nomiss=core_b)
    keys = list(next(iter(rows.values())))
    with open(f"{T.HERE}/data/estimates.tsv", "w") as f:
        f.write("bench\t" + "\t".join(keys) + "\n")
        for b, r in rows.items():
            f.write(b + "\t" + "\t".join(str(r[k]) for k in keys) + "\n")

    sp = lambda b, x: T.sc(b) / x
    gm = lambda S, k: math.exp(sum(math.log(sp(b, rows[b][k])) for b in S) / len(S))
    label = {"rtl": "final build, measured", "bp_perfect": "perfect branch prediction",
             "no_decline": "no declined (line-crossing) bundles", "no_dmiss": "no D$ misses",
             "inplace_ideal": "in-place calls at their bound (dct4 only)",
             "bound_a": "bound (a)", "bound_a_bp": "bound (a), perfect branch prediction",
             "bound_a_2mem": "bound (a), 2 memory ops per bundle",
             "bound_a_2mem_bp": "bound (a), 2 memory ops + perfect prediction",
             "bound_b": "bound (b)", "bound_b_2mem": "bound (b), 2 memory ops per bundle",
             "bound_b_nomiss": "bound (b), no D$ misses"}
    print("All rows are estimates from the trace model, except `final build, measured`.\n")
    print("## Team-method geomean speedups\n")
    print("| scenario | 5 headline | all 10 | vs final (5) |")
    print("| --- | ---: | ---: | ---: |")
    g0 = gm(T.HEAD, "rtl")
    for k in keys:
        print(f"| {label[k]} | {gm(T.HEAD, k):.3f} | {gm(T.BENCHES, k):.3f} | {gm(T.HEAD, k) / g0:.3f}× |")
    print("\n## Per benchmark (cycles)\n")
    print("| benchmark | " + " | ".join(label[k] for k in keys) + " |")
    print("| --- |" + " ---: |" * len(keys))
    for b in T.BENCHES:
        print(f"| {T.short(b)} | " + " | ".join(f"{rows[b][k]:,}" for k in keys) + " |")


if __name__ == "__main__":
    main()
