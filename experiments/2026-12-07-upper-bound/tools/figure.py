#!/usr/bin/env python3
"""figure.py: where the final build's cycles go, per benchmark, as shares of its RTL cycles.
Same style and palette as notes/report/make_figures.py (blue / orange / aqua validated; orange
and aqua are below 3:1 on white, so the large segments carry direct labels and README §4 has
the numbers as a table). Gray = not modelled (neutral, not a series hue).
Usage: source scripts/env.sh; python3 tools/figure.py -> figures/cycle_breakdown.png"""
import os, sys
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import tables as T          # noqa: E402  (prints the tables; output discarded below)

BLUE, ORANGE, AQUA = "#257de0", "#f47230", "#00b894"
INK, INK2, GRID, AXIS, GRAY = "#191919", "#666666", "#e7e7e7", "#c2c2c2", "#c8c8c8"
plt.rcParams.update({"font.family": "DejaVu Sans", "font.size": 10, "axes.edgecolor": AXIS,
                     "xtick.color": INK2, "ytick.color": INK, "axes.titlesize": 11,
                     "axes.titleweight": "bold", "axes.titlelocation": "left", "savefig.dpi": 200})

rows = []
for b in T.BENCHES:
    p = T.bound_b_parts(b); a = T.A[(b, "final")]
    core_a, model, rtl = int(a["bound_a"]), int(a["model"]), T.C[(b, "final")]
    floor = p[3] + p[5]
    overhead = core_a - p[3] + T.dc(b, "final") - p[5] + T.ic(b, "final")
    sched = model - core_a
    rest = rtl - floor - overhead - sched
    rows.append((T.short(b) + (" *" if b in T.HEAD else ""), [floor, overhead, sched, rest], rtl))

segs = [("bound (b): essential memory ops + D$ misses", BLUE),
        ("code overhead: integer, control, spills, I$", ORANGE),
        ("schedule: same instructions, better packing", AQUA),
        ("not modelled", GRAY)]
fig, ax = plt.subplots(figsize=(8.6, 4.6))
for i, (name, parts, rtl) in enumerate(reversed(rows)):
    left = 0.0
    for (lab, col), v in zip(segs, parts):
        w = v / rtl * 100
        ax.barh(i, w - 0.3 if w > 0.6 else w, left=left, height=0.62, color=col, linewidth=0)
        if w >= 9:
            ax.text(left + w / 2, i, f"{w:.0f}%", ha="center", va="center", fontsize=8.5,
                    color="white" if col == BLUE else INK)
        left += w
ax.set_yticks(range(len(rows)), [r[0] for r in reversed(rows)])
ax.set_xlim(0, 100); ax.set_xlabel("share of the final build's RTL cycles (%)", color=INK2)
for s in ("top", "right", "left"):
    ax.spines[s].set_visible(False)
ax.tick_params(length=0); ax.grid(axis="x", color=GRID, linewidth=0.8); ax.set_axisbelow(True)
ax.set_title("Final phase-4 build: where the cycles go (* = team headline set)")
ax.legend([plt.Rectangle((0, 0), 1, 1, color=c) for _, c in segs], [l for l, _ in segs],
          loc="upper center", bbox_to_anchor=(0.45, -0.13), ncol=2, frameon=False, fontsize=8.5)
out = os.path.join(T.HERE, "figures"); os.makedirs(out, exist_ok=True)
fig.tight_layout(); fig.savefig(os.path.join(out, "cycle_breakdown.png"), bbox_inches="tight",
                                facecolor="white")
print("wrote figures/cycle_breakdown.png", file=sys.stderr)
