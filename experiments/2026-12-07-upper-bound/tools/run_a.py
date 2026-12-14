#!/usr/bin/env python3
"""run_a.py: issue model and bound (a) for the 10 CMSIS benchmarks x 4 builds.

Builds (same ELFs as the RTL numbers in experiments/2026-11-29-phase4-perf/data/cmsis_cycles.tsv):
  gcc   GCC scalar (`*_scalar_wally.elf`, 2.4), RTL on starbug
  hand  team hand-scheduled (`*_vliw_wally.elf`, 2.4)
  base  LLVM baseline, predict off (2.9)
  final final phase-4 build (4.3)
Bound (a) uses the trace with data addresses (memory dependences through the same address).
Writes data/bound_a.tsv and logs/bound_a_functions.tsv (bound split per function and per
binding term). Traces are cached under build/experiments/2026-12-07-upper-bound/traces/.
Usage: source scripts/env.sh; run_a.py"""
import csv, os
from collections import Counter
from concurrent.futures import ProcessPoolExecutor
import ublib as u

WS = u.WS; B = f"{WS}/build/experiments"
HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
BENCHES = ["biquad_cascade_df2T_f32_sos3_n1", "biquad_cascade_df2T_f32_sos3_n128",
           "dct4_512_f32", "dct4_2048_f32", "fir_f32_taps256_n1", "fir_f32_taps256_n128",
           "lms_f32_taps256_n1", "lms_f32_taps256_n128", "rfft512_f32", "rfft2048_f32"]
ELF = {
    "gcc": f"{B}/2026-11-28-embench/C/embench_starbug/{{b}}/{{b}}_scalar_wally.elf",
    "hand": f"{B}/2026-11-28-embench/C/embench_starbug/{{b}}/{{b}}_vliw_wally.elf",
    "base": f"{B}/2026-11-28-coverage-ilp/predict_off/embench_starbug/{{b}}/{{b}}_starbug.elf",
    "final": f"{B}/2026-11-29-phase4-verify/cmsis/embench_starbug/{{b}}/{{b}}_starbug.elf",
}
CACHE = f"{B}/2026-12-07-upper-bound/traces"


def one(job):
    b, step = job
    elf = ELF[step].format(b=b)
    winm = u.trace_window_mem(elf, f"{CACHE}/mem__{step}__{b}.txt.gz")
    win = [(pc, w) for pc, w, _ in winm]
    assert win == u.trace_window(elf, f"{CACHE}/{step}__{b}.txt.gz")
    f = u.func_of(u.symbols(elf))
    cyc, st = u.model(win)
    lb, acc = u.bound_a(winm, f)
    cc = u.class_counts(win)
    return b, step, len(win), cc, cyc, st, lb, acc


def main():
    rtl = {(r["bench"], r["step"]): int(r["CCNT"]) for r in
           csv.DictReader(open(f"{WS}/experiments/2026-11-29-phase4-perf/data/cmsis_cycles.tsv"), delimiter="\t")}
    jobs = [(b, s) for b in BENCHES for s in ELF]
    with ProcessPoolExecutor(8) as ex:
        res = list(ex.map(one, jobs))
    cols = ["bench", "build", "rtl", "model", "bound_a", "instr", "hint", "load", "store", "fpu",
            "fpdiv", "alu", "mul", "div", "branch", "jump", "other", "bundles", "declined", "taken", "stall",
            "a_lane0", "a_width", "a_dep", "a_control"]
    with open(f"{HERE}/data/bound_a.tsv", "w") as fo, open(f"{HERE}/logs/bound_a_functions.tsv", "w") as ff:
        fo.write("\t".join(cols) + "\n")
        ff.write("bench\tbuild\tfunction\tbound_a\tlane0\twidth\tdep\tcontrol\n")
        for b, s, n, cc, cyc, st, lb, acc in res:
            tot = Counter()
            for fn, c in sorted(acc.items(), key=lambda kv: -sum(kv[1].values())):
                tot.update(c)
                ff.write(f"{b}\t{s}\t{fn}\t{sum(c.values())}\t{c['lane0']}\t{c['width']}\t{c['dep']}\t{c['control']}\n")
            known = sum(cc[k] for k in ("hint", "load", "store", "fpu", "fpdiv", "alu", "mul", "branch", "jump"))
            row = [b, s, rtl.get((b, s), ""), cyc, lb, n, cc["hint"], cc["load"], cc["store"], cc["fpu"],
                   cc["fpdiv"], cc["alu"], cc["mul"], cc["div"], cc["branch"], cc["jump"], n - known,
                   st["bundles"], st["declined"], st["taken"], st["stall"],
                   tot["lane0"], tot["width"], tot["dep"], tot["control"]]
            assert sum(tot.values()) == lb, (b, s)
            fo.write("\t".join(map(str, row)) + "\n")
    print(open(f"{HERE}/data/bound_a.tsv").read())


if __name__ == "__main__":
    main()
