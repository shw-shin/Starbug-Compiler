#!/usr/bin/env python3
"""make_figures.py: figures for notes/report/report(.ko).md (phases 1-4 overview).

Data sources (all committed):
  - experiments/2026-11-29-phase4-perf/data/cmsis_cycles.tsv, int_cycles.tsv (RTL cycles,
    every step from GCC scalar to the final phase-4 build; collected in 4.4)
  - numbers quoted from the phase summaries and experiment READMEs (marked SRC below)
Style: notes/report uses one sans face, hairline grid, thin bars with value labels at the
tip, palette slots blue / orange / aqua (validated: CVD adjacent dE >= 12.6; orange and
aqua are below 3:1 on white, so every figure carries direct labels and the report gives
the same numbers as a table).
Usage: source scripts/env.sh; python3 notes/report/make_figures.py  -> notes/report/figures/*.png
"""
import csv, math, os
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt

HERE = os.path.dirname(os.path.abspath(__file__))
WS = os.path.dirname(os.path.dirname(HERE))
FIG = os.path.join(HERE, "figures")
os.makedirs(FIG, exist_ok=True)

BLUE, ORANGE, AQUA = "#257de0", "#f47230", "#00b894"
INK, INK2, GRID, AXIS, GRAY = "#191919", "#666666", "#e7e7e7", "#c2c2c2", "#9c9c9c"
plt.rcParams.update({
    "font.family": "DejaVu Sans", "font.size": 10, "axes.edgecolor": AXIS, "axes.linewidth": 0.8,
    "axes.labelcolor": INK2, "xtick.color": INK2, "ytick.color": INK2, "text.color": INK,
    "axes.titlesize": 11, "axes.titleweight": "bold", "axes.titlecolor": INK, "axes.titlelocation": "left",
    "figure.facecolor": "white", "axes.facecolor": "white", "savefig.dpi": 200,
    "legend.frameon": False, "legend.fontsize": 9,
})

def style(ax, grid_axis="y"):
    for s in ("top", "right"):
        ax.spines[s].set_visible(False)
    ax.grid(axis=grid_axis, color=GRID, linewidth=0.8)
    ax.set_axisbelow(True)
    ax.tick_params(length=0)

def save(fig, name):
    fig.tight_layout()
    fig.savefig(os.path.join(FIG, name), bbox_inches="tight")
    plt.close(fig)
    print("wrote", name)

def bar_labels(ax, bars, fmt, horizontal=False, pad=3):
    for b in bars:
        v = b.get_width() if horizontal else b.get_height()
        if horizontal:
            ax.annotate(fmt(v), (v, b.get_y() + b.get_height() / 2), xytext=(pad, 0),
                        textcoords="offset points", va="center", ha="left", fontsize=8.5, color=INK)
        else:
            ax.annotate(fmt(v), (b.get_x() + b.get_width() / 2, v), xytext=(0, pad),
                        textcoords="offset points", ha="center", va="bottom", fontsize=8.5, color=INK)

def grouped(ax, cats, series, width=0.34, fmt=lambda v: f"{v:.2f}", horizontal=False):
    n = len(series)
    for i, (label, vals, color) in enumerate(series):
        pos = [k + (i - (n - 1) / 2) * width for k in range(len(cats))]
        if horizontal:
            bars = ax.barh(pos, vals, height=width, color=color, label=label, edgecolor="white", linewidth=1.5)
        else:
            bars = ax.bar(pos, vals, width=width, color=color, label=label, edgecolor="white", linewidth=1.5)
        bar_labels(ax, bars, fmt, horizontal)
    if horizontal:
        ax.set_yticks(range(len(cats)), cats)
    else:
        ax.set_xticks(range(len(cats)), cats)

# ---------------------------------------------------------------- data from 4.4
cm = {}
for r in csv.DictReader(open(f"{WS}/experiments/2026-11-29-phase4-perf/data/cmsis_cycles.tsv"), delimiter="\t"):
    cm.setdefault(r["bench"], {})[r["step"]] = int(r["CCNT"])
it = {}
for r in csv.DictReader(open(f"{WS}/experiments/2026-11-29-phase4-perf/data/int_cycles.tsv"), delimiter="\t"):
    it.setdefault(r["kernel"], {})[r["step"]] = int(r["cycles"])
HEAD = ["fir_f32_taps256_n128", "biquad_cascade_df2T_f32_sos3_n128", "lms_f32_taps256_n128", "dct4_512_f32", "rfft512_f32"]
SHORT = lambda n: n.replace("biquad_cascade_df2T_f32_sos3_", "biquad_").replace("_f32_taps256", "").replace("_f32", "")
gm = lambda xs: math.exp(sum(map(math.log, xs)) / len(xs))
team = lambda b, s: cm[b]["gcc_rv32gc"] / cm[b][s]

# ---------------------------------------------------------------- phase 1
# SRC: phase1-summary §2 (1.7) and experiments/2026-11-27-handsched-bench: warm speedups
fig, ax = plt.subplots(figsize=(6.2, 3.2))
grouped(ax, ["dot product", "FIR", "FFT"],
        [("Team report (method not documented)", [1.51, 1.38, 1.22], ORANGE),
         ("Reproduced on RTL (warm I-cache)", [1.467, 1.374, 1.250], BLUE)])
ax.set_ylim(0, 1.8); ax.set_ylabel("Speedup over scalar (×)")
ax.set_title("Phase 1 · Hand-scheduled integer kernels")
style(ax); ax.legend(loc="upper right", ncol=1)
save(fig, "fig1_phase1_handsched.png")

# SRC: phase1-summary §2 (1.9) bundle_gap_probe, cycles per loop iteration (12 instructions)
fig, ax = plt.subplots(figsize=(6.2, 2.4))
cats = ["Scalar (no hints)", "Bundles with a NOP between", "Bundles back to back"]
bars = ax.barh(cats, [12, 7, 6], height=0.5, color=BLUE, edgecolor="white", linewidth=1.5)
bar_labels(ax, bars, lambda v: f"{v:.0f} cycles", horizontal=True)
ax.invert_yaxis(); ax.set_xlim(0, 14); ax.set_xlabel("Cycles per loop iteration (same 12 instructions)")
ax.set_title("Phase 1 · Bundles issue in parallel; no NOP is needed")
style(ax, "x")
save(fig, "fig2_phase1_bundle_issue.png")

# ---------------------------------------------------------------- phase 2
cats = [SHORT(b) for b in HEAD] + ["geomean (5)"]
hand = [team(b, "hand") for b in HEAD]; base = [team(b, "base") for b in HEAD]
hand.append(gm(hand)); base.append(gm(base))
fig, ax = plt.subplots(figsize=(7.4, 3.4))
grouped(ax, cats, [("Hand-scheduled (team)", hand, ORANGE), ("LLVM baseline (team V2, reproduced 5/5)", base, BLUE)])
ax.set_ylim(0, 2.25); ax.set_ylabel("Speedup over GCC scalar on rv32gc (×)")
ax.set_title("Phase 2 · Team's headline table, reproduced to the cycle")
style(ax); ax.legend(loc="upper right")
save(fig, "fig3_phase2_headline.png")

# ---------------------------------------------------------------- phase 3
# SRC: experiments/2026-11-28-kernel-bottlenecks README, RTL cycles per 8-tap iteration
fig, ax = plt.subplots(figsize=(6.2, 3.0))
grouped(ax, ["lms filter loop", "lms update loop", "fir loop"],
        [("Hand-scheduled", [30, 41, 29], ORANGE), ("LLVM baseline", [30, 53, 30], BLUE)],
        fmt=lambda v: f"{v:.0f}")
ax.set_ylim(0, 62); ax.set_ylabel("RTL cycles per 8 taps")
ax.set_title("Phase 3 · The lms gap is one loop: update, 41 vs 53 cycles")
style(ax); ax.legend(loc="upper left")
save(fig, "fig4_phase3_hot_loops.png")

# ---------------------------------------------------------------- phase 4: steps
steps = [("base", "Baseline\n(phase 2)"), ("fix", "+ branch\nfixpoint"), ("ia4", "+ scalar\ninterleave"),
         ("final", "+ look-ahead 4\n(final)")]
v5 = [gm([team(b, s) for b in HEAD]) for s, _ in steps]
v10 = [gm([team(b, s) for b in cm]) for s, _ in steps]
h5, h10 = gm([team(b, "hand") for b in HEAD]), gm([team(b, "hand") for b in cm])
fig, ax = plt.subplots(figsize=(7.0, 3.4))
grouped(ax, [l for _, l in steps], [("5 headline benchmarks", v5, BLUE), ("all 10 benchmarks", v10, AQUA)], width=0.32,
        fmt=lambda v: f"{v:.3f}")
ax.axhline(h5, color=ORANGE, linewidth=2, label=f"hand-scheduled, 5 benchmarks ({h5:.3f})")
ax.set_ylim(1.0, 1.8); ax.set_ylabel("Geomean speedup (×, 1.0 = scalar)")
ax.set_title("Phase 4 · Step by step, the compiler passes hand scheduling")
style(ax); ax.legend(loc="upper left")
save(fig, "fig5_phase4_steps.png")

# per-benchmark LLVM / hand
order = sorted(cm, key=lambda b: cm[b]["hand"] / cm[b]["final"])
fig, ax = plt.subplots(figsize=(7.0, 4.4))
grouped(ax, [SHORT(b) for b in order],
        [("LLVM baseline (phase 2)", [cm[b]["hand"] / cm[b]["base"] for b in order], GRAY),
         ("Final build (phase 4)", [cm[b]["hand"] / cm[b]["final"] for b in order], BLUE)],
        width=0.36, fmt=lambda v: f"{v:.2f}", horizontal=True)
ax.axvline(1.0, color=INK2, linewidth=1)
ax.annotate("hand-scheduled = 1.0", (1.0, len(order) - 0.45), xytext=(4, 0), textcoords="offset points",
            fontsize=8.5, color=INK2, va="center")
ax.set_xlim(0.6, 1.5); ax.set_xlabel("Hand-scheduled cycles / LLVM cycles (> 1: LLVM faster)")
ax.set_title("Phase 4 · LLVM against hand scheduling, per benchmark")
style(ax, "x"); ax.legend(loc="lower right")
save(fig, "fig6_phase4_vs_hand.png")

# lms and fir across steps (small multiples, cycles)
fig, axs = plt.subplots(1, 2, figsize=(8.2, 3.2))
for ax, b, title in ((axs[0], "lms_f32_taps256_n128", "lms_n128"), (axs[1], "fir_f32_taps256_n128", "fir_n128")):
    vals = [cm[b][s] / 1000 for s, _ in steps]
    bars = ax.bar(range(4), vals, width=0.55, color=BLUE, edgecolor="white", linewidth=1.5)
    for bb in bars:   # value inside the bar top (white on blue), clear of the hand-scheduled line
        ax.annotate(f"{bb.get_height():.0f}k", (bb.get_x() + bb.get_width() / 2, bb.get_height()), xytext=(0, -14),
                    textcoords="offset points", ha="center", fontsize=8.5, color="white", fontweight="bold")
    ax.axhline(cm[b]["hand"] / 1000, color=ORANGE, linewidth=2)
    ax.set_xticks(range(4), [l for _, l in steps], fontsize=8)
    ax.set_title(f"{title}: RTL cycles (thousands)\norange line: hand-scheduled, {cm[b]['hand']/1000:.0f}k", fontsize=10)
    ax.set_ylim(0, max(vals) * 1.18)
    style(ax)
fig.suptitle("Phase 4 · The two kernels analysed in phase 3", x=0.01, ha="left", fontweight="bold", fontsize=11)
save(fig, "fig7_phase4_lms_fir.png")

# unroll knee (SRC: experiments/2026-11-28-unroll-knobs/logs/int_sweep.md)
fac = [1, 2, 4, 8, 16, 32]
k13 = [1.138, 1.361, 1.624, 1.529, 1.267, 0.887]
k4 = [1.257, 1.650, 1.715, 1.677, 1.498, 0.818]
fig, ax = plt.subplots(figsize=(6.4, 3.2))
for vals, lab, col, ref in ((k13, "13 integer kernels", BLUE, 1.577), (k4, "team's sweep set (4 kernels)", AQUA, 1.696)):
    ax.plot(fac, vals, color=col, linewidth=2, marker="o", markersize=7, markeredgecolor="white", markeredgewidth=2, label=lab)
    ax.annotate(f"{vals[2]:.3f}", (4, vals[2]), xytext=(0, 7) if ref > 1.6 else (0, -15), textcoords="offset points",
                ha="center", fontsize=8.5)
ax.annotate("team's claimed knee: 8", (8, 0.86), xytext=(4, 0), textcoords="offset points", fontsize=8.5, color=INK2)
ax.axvline(8, color=AXIS, linewidth=1)
ax.set_xscale("log", base=2); ax.set_xticks(fac, [str(f) for f in fac])
ax.set_xlabel("Unroll factor (honoured with the phase 4 fix)"); ax.set_ylabel("Speedup vs clang scalar (×)")
ax.set_ylim(0.75, 1.85)
ax.set_title("Phase 4 · Once the unroll knob works, the knee is 4")
style(ax); ax.legend(loc="lower left")
save(fig, "fig8_phase4_unroll_knee.png")

# packetizer look-ahead (SRC: experiments/2026-11-29-multi-accumulator, loop model, 4 accumulators)
la = [2, 4, 8, 16, 32, 64]
fir = [40, 38, 45, 47, 50, 50]; lms = [41, 41, 43, 49, 49, 49]
fig, ax = plt.subplots(figsize=(6.4, 3.2))
ax.plot(la, fir, color=BLUE, linewidth=2, marker="o", markersize=7, markeredgecolor="white", markeredgewidth=2, label="fir filter loop")
ax.plot(la, lms, color=AQUA, linewidth=2, marker="o", markersize=7, markeredgecolor="white", markeredgewidth=2, label="lms filter loop")
ax.axhline(34, color=INK2, linewidth=1)
ax.annotate("memory floor: 32 loads + 2 = 34", (2, 34), xytext=(0, -12), textcoords="offset points", fontsize=8.5, color=INK2)
ax.annotate("default 64", (64, 50), xytext=(0, 7), textcoords="offset points", ha="center", fontsize=8.5)
ax.annotate("4 → 38", (4, 38), xytext=(0, -14), textcoords="offset points", ha="center", fontsize=8.5)
ax.set_xscale("log", base=2); ax.set_xticks(la, [str(v) for v in la])
ax.set_xlabel("Packetizer look-ahead (instructions)"); ax.set_ylabel("Model cycles per 16 taps")
ax.set_ylim(28, 56)
ax.set_title("Phase 4 · A short look-ahead removes load→use stalls")
style(ax); ax.legend(loc="upper left")
save(fig, "fig9_phase4_lookahead.png")

# integer kernels baseline vs final
ks = sorted(it, key=lambda k: it[k]["clang"] / it[k]["final"])
fig, ax = plt.subplots(figsize=(7.0, 5.0))
grouped(ax, ks, [("Baseline (phase 3 runner default)", [it[k]["clang"] / it[k]["base"] for k in ks], GRAY),
                 ("Final build (phase 4)", [it[k]["clang"] / it[k]["final"] for k in ks], BLUE)],
        width=0.36, fmt=lambda v: f"{v:.2f}", horizontal=True)
ax.set_xlim(0, 3.3); ax.set_xlabel("Speedup vs clang scalar (×)")
ax.set_title("Phase 4 · Integer kernels (geomean 1.579 → 1.634)")
style(ax, "x"); ax.legend(loc="lower right")
save(fig, "fig10_phase4_integer.png")
