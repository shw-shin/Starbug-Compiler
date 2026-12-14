#!/usr/bin/env python3
"""Analyze the embench_starbug runs (plan 2.6, 2.7) and compare with the team's numbers.

Usage: analyze.py <summary.tsv> <team benchmark_summary.csv>   -> markdown on stdout

Team reference numbers (all Questa, kernel-region mcycle = CCNT):
  - CSV: hw/cvw/examples/C/embench_starbug/presentation_assets/benchmark_summary.csv
         scalar (rv32gc), hand-scheduled ELF on rv32gc, hand-scheduled on starbug
  - V2:  starbug-llvm docs/paper/02-results.md §1 (layout pass on; 5 benchmarks; headline)
  - V1:  same file §3 (before the layout pass; 10 benchmarks)
"""
import csv
import math
import sys

SHORT = {
    "biquad_cascade_df2T_f32_sos3_n1": "biquad_n1",
    "biquad_cascade_df2T_f32_sos3_n128": "biquad_n128",
    "dct4_512_f32": "dct4_512",
    "dct4_2048_f32": "dct4_2048",
    "fir_f32_taps256_n1": "fir_n1",
    "fir_f32_taps256_n128": "fir_n128",
    "lms_f32_taps256_n1": "lms_n1",
    "lms_f32_taps256_n128": "lms_n128",
    "rfft512_f32": "rfft512",
    "rfft2048_f32": "rfft2048",
}
HEADLINE = ["fir_f32_taps256_n128", "biquad_cascade_df2T_f32_sos3_n128", "lms_f32_taps256_n128",
            "dct4_512_f32", "rfft512_f32"]
V2 = {"fir_f32_taps256_n128": 126546, "biquad_cascade_df2T_f32_sos3_n128": 3134,
      "lms_f32_taps256_n128": 345839, "dct4_512_f32": 54972, "rfft512_f32": 23775}
V1 = {"biquad_cascade_df2T_f32_sos3_n1": 159, "biquad_cascade_df2T_f32_sos3_n128": 3279,
      "dct4_512_f32": 55179, "dct4_2048_f32": 242222, "fir_f32_taps256_n1": 2235,
      "fir_f32_taps256_n128": 126983, "lms_f32_taps256_n1": 3984, "lms_f32_taps256_n128": 358752,
      "rfft512_f32": 23984, "rfft2048_f32": 94704}


def gmean(xs):
    return math.exp(sum(math.log(x) for x in xs) / len(xs))


def main():
    runs = {}
    with open(sys.argv[1]) as f:
        for r in csv.DictReader(f, delimiter="\t"):
            runs[(r["config"], r["elf"].split("__")[-1])] = r  # run_bench.sh names runs <dir>__<elf> since plan 2.7
    team = {}
    with open(sys.argv[2]) as f:
        for r in csv.DictReader(f):
            team[r["benchmark"]] = r

    def cc(cfg, bench, variant):
        r = runs.get((cfg, f"{bench}_{variant}"))
        return int(r["CCNT"]) if r and r["CCNT"] not in ("-", "") else None

    def res(cfg, bench, variant):
        r = runs.get((cfg, f"{bench}_{variant}"))
        return (r["result"].replace("TEST ", ""), r["SNR"]) if r else ("-", "-")

    benches = sorted(SHORT, key=lambda b: list(SHORT).index(b))
    out = []
    p = out.append

    p("### A. Cycles (CCNT) vs the team's numbers\n")
    p("Ours = local Verilator (`starbug-verilator`); team = Questa. `=` means identical.\n")
    p("| benchmark | scalar rv32gc (ours / team) | hand on rv32gc (ours / team) | hand on starbug (ours / team) | LLVM on starbug (ours) | team V2 LLVM | team V1 LLVM |")
    p("|---|---|---|---|---:|---:|---:|")
    exact = {"scalar": 0, "hand_rv": 0, "hand_sb": 0}
    for b in benches:
        t = team[b]
        s, hr, hs, l = cc("rv32gc", b, "scalar_wally"), cc("rv32gc", b, "vliw_wally"), cc("starbug", b, "vliw_wally"), cc("starbug", b, "starbug")
        ts, thr, ths = int(t["scalar_cycles"]), int(t["vliw_cycles_rv32gc"]), int(t["starbug_cycles"])
        exact["scalar"] += s == ts
        exact["hand_rv"] += hr == thr
        exact["hand_sb"] += hs == ths
        fmt = lambda a, b_: f"{a:,} {'=' if a == b_ else '≠ ' + format(b_, ',')}"
        p(f"| `{SHORT[b]}` | {fmt(s, ts)} | {fmt(hr, thr)} | {fmt(hs, ths)} | {l:,} | "
          f"{format(V2[b], ',') if b in V2 else '—'} | {format(V1[b], ',')} |")
    p(f"\nIdentical to the team: scalar {exact['scalar']}/10, hand on rv32gc {exact['hand_rv']}/10, "
      f"hand on starbug {exact['hand_sb']}/10.\n")

    p("### B. LLVM vs the team's LLVM numbers\n")
    p("| benchmark | ours | team V2 (layout on) | ours / V2 | team V1 (no layout pass) | ours / V1 |")
    p("|---|---:|---:|---:|---:|---:|")
    for b in benches:
        l = cc("starbug", b, "starbug")
        v2 = V2.get(b)
        p(f"| `{SHORT[b]}` | {l:,} | {format(v2, ',') if v2 else '—'} | "
          f"{f'{l / v2:.3f}' if v2 else '—'} | {V1[b]:,} | {l / V1[b]:.3f} |")
    p("")

    p("### C. Correctness (SNR check printed by each benchmark)\n")
    p("| benchmark | scalar rv32gc | scalar starbug | hand starbug | LLVM starbug |")
    p("|---|---|---|---|---|")
    for b in benches:
        cells = []
        for cfg, v in (("rv32gc", "scalar_wally"), ("starbug", "scalar_wally"), ("starbug", "vliw_wally"), ("starbug", "starbug")):
            r, snr = res(cfg, b, v)
            cells.append(f"{r} ({snr} dB)" if snr != "-" else r)
        p(f"| `{SHORT[b]}` | " + " | ".join(cells) + " |")
    p("")

    def table_speedup(title, base_cfg):
        p(title)
        p("| benchmark | scalar | hand | LLVM | hand × | LLVM × | LLVM / hand |")
        p("|---|---:|---:|---:|---:|---:|---:|")
        hs_all, ls_all, hs_h, ls_h = [], [], [], []
        for b in benches:
            s = cc(base_cfg, b, "scalar_wally")
            h, l = cc("starbug", b, "vliw_wally"), cc("starbug", b, "starbug")
            hx, lx = s / h, s / l
            hs_all.append(hx); ls_all.append(lx)
            if b in HEADLINE:
                hs_h.append(hx); ls_h.append(lx)
            mark = " (5)" if b in HEADLINE else ""
            p(f"| `{SHORT[b]}`{mark} | {s:,} | {h:,} | {l:,} | {hx:.3f} | {lx:.3f} | {lx / hx:.3f} |")
        p(f"| **geomean, 5 headline** | | | | **{gmean(hs_h):.3f}** | **{gmean(ls_h):.3f}** | **{gmean(ls_h) / gmean(hs_h):.3f}** |")
        p(f"| **geomean, all 10** | | | | **{gmean(hs_all):.3f}** | **{gmean(ls_all):.3f}** | **{gmean(ls_all) / gmean(hs_all):.3f}** |")
        p("")
        return gmean(hs_h), gmean(ls_h), gmean(hs_all), gmean(ls_all)

    t1 = table_speedup("### D. Speedup, team method (scalar on rv32gc, VLIW on starbug)\n", "rv32gc")
    t2 = table_speedup("### E. Speedup, same core (scalar and VLIW both on starbug)\n", "starbug")

    p("### F. Headline comparison\n")
    p("| | hand × (5) | LLVM × (5) | LLVM / hand (5) | hand × (10) | LLVM × (10) |")
    p("|---|---:|---:|---:|---:|---:|")
    p("| team, midterm / 02-results §1 (V2) | 1.465 | 1.402 | 0.956 | | |")
    p("| team, 02-results §3 (V1, no layout pass) | | | | 1.404 | 1.316 |")
    p(f"| ours, team method | {t1[0]:.3f} | {t1[1]:.3f} | {t1[1] / t1[0]:.3f} | {t1[2]:.3f} | {t1[3]:.3f} |")
    p(f"| ours, same core | {t2[0]:.3f} | {t2[1]:.3f} | {t2[1] / t2[0]:.3f} | {t2[2]:.3f} | {t2[3]:.3f} |")
    print("\n".join(out))


if __name__ == "__main__":
    main()
