#!/usr/bin/env python3
"""run_b.py: bound (b) ingredients per benchmark and build -> data/bound_b.tsv.

For every build's window trace (with data addresses, Spike --log-commits):
  M  data loads + stores (not sp-based)          F  FP operations
  R  longest dependence chain of the essential work (ublib.essential)
  stack_mem  sp-based loads + stores (spills, saves) -- for the gap breakdown
Usage: source scripts/env.sh; run_b.py"""
from concurrent.futures import ProcessPoolExecutor
import ublib as u
from run_a import BENCHES, ELF, HERE, CACHE


def one(job):
    b, s = job
    wm = u.trace_window_mem(ELF[s].format(b=b), f"{CACHE}/mem__{s}__{b}.txt.gz")
    M, F, R = u.essential(wm)
    stack = sum(1 for pc, w, a in wm if u.hint_n(w) is None
                and u.decode(pc, w).cls in ("load", "store") and u.mem_base_is_sp(w))
    return b, s, M, F, R, stack


if __name__ == "__main__":
    with ProcessPoolExecutor(8) as ex:
        res = list(ex.map(one, [(b, s) for b in BENCHES for s in ELF]))
    with open(f"{HERE}/data/bound_b.tsv", "w") as f:
        f.write("bench\tbuild\tM_data_mem\tF_fp\tR_chain\tstack_mem\n")
        for r in res:
            f.write("\t".join(map(str, r)) + "\n")
    print(open(f"{HERE}/data/bound_b.tsv").read())
