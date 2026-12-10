"""RENE Fig. effort: share of functions whose first deleted line is among the first k lines read, for each reading
order. (a) BigVul full test split, all 760 deletion pairs. (b) the 369 post-2020 deletion pairs, with LineVul.
Reading orders are recomputed with the paper's code; LineVul orders come from analyses/linevul/out.
Run with the RP .venv python3. Usage: python3 make_fig_effort.py  ->  paper/figures/fig_effort_rene.pdf, data json"""
import os, sys, json
import numpy as np
HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.dirname(os.path.dirname(HERE))
sys.argv = [sys.argv[0], "full"]
sys.path.insert(0, os.path.join(ROOT, "rene", "reanalysis"))
import a1_narrow_sinks as A1  # noqa: E402  (chdirs into the workspace, asserts tree-sitter)
from rq1_baselines import changed_lines, slice_and_criteria  # noqa: E402
from rq1_inspection_effort import sink_proximity_order  # noqa: E402
import matplotlib  # noqa: E402
matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402

BLUE, ORANGE, AQUA, PURPLE = "#2a78d6", "#eb6834", "#1baf7a", "#7c5cc4"
INK2, GRID = "#52514e", "#d9d8d4"
plt.rcParams.update({
    "font.family": "sans-serif", "font.sans-serif": ["DejaVu Sans", "Arial"], "font.size": 7.5,
    "axes.labelsize": 7.5, "axes.titlesize": 8, "axes.titleweight": "bold", "xtick.labelsize": 7,
    "ytick.labelsize": 7, "legend.fontsize": 7, "axes.spines.top": False, "axes.spines.right": False,
    "axes.edgecolor": INK2, "axes.linewidth": 0.6, "xtick.color": INK2, "ytick.color": INK2,
    "axes.grid": True, "grid.color": GRID, "grid.linewidth": 0.5, "axes.axisbelow": True,
    "figure.constrained_layout.use": True, "savefig.bbox": "tight", "savefig.pad_inches": 0.02,
    "pdf.fonttype": 42, "ps.fonttype": 42})
KS = list(range(0, 31))


def first(order, dels):
    pos = {li: j for j, li in enumerate(order)}
    return min(pos[d] for d in dels)


def row(fb, dels, extra=None):
    fbl = fb.splitlines(); n = len(fbl)
    S, _c, sinks = slice_and_criteria(fb)
    r = {"n": n, "d": len(dels), "top_down": min(dels),
         "sink_proximity": first(sink_proximity_order(S, sinks, n), dels),
         "longest_first": first(sorted(range(n), key=lambda li: (-len(fbl[li].strip()), li)), dels)}
    if extra is not None:
        r["linevul"] = first(extra, dels)
    return r


def cdf(rows, key):
    return [float(np.mean([r[key] < k for r in rows])) for k in KS]


def random_cdf(rows):
    out = []
    for k in KS:
        v = []
        for r in rows:
            p = 1.0
            for j in range(min(k, r["n"])):
                p *= max(0, r["n"] - r["d"] - j) / (r["n"] - j)
            v.append(1 - p)
        out.append(float(np.mean(v)))
    return out


def main():
    full = []
    for p in A1.pairs_with_meta(A1.load_all_rows(A1.DATA)):
        dels, _ = changed_lines(p["func_before"].splitlines(), p["func_after"].splitlines())
        if p["func_before"].splitlines() and dels:
            full.append(row(p["func_before"], dels))
    rec = json.load(open(os.path.join(ROOT, "rene", "linevul", "out", "recent_pairs.json")))
    lv = json.load(open(os.path.join(ROOT, "rene", "linevul", "out", "linevul_scores.json")))
    recent = [row(r["func_before"], set(r["dels"]), l["order_linevul"]) for r, l in zip(rec, lv)]
    pops = [(f"(a) BigVul test split, {len(full)} fixes", full, False),
            (f"(b) Fixes since 2020, {len(recent)} fixes", recent, True)]
    fig, axes = plt.subplots(1, 2, figsize=(7.1, 2.0), sharey=True)
    data = {"ks": KS}
    for ax, (title, rows, with_lv) in zip(axes, pops):
        series = [("Sink-distance order (slice)", cdf(rows, "sink_proximity"), BLUE, "-", "o"),
                  ("Longest line first", cdf(rows, "longest_first"), AQUA, (0, (5, 2)), "s"),
                  ("Top-down", cdf(rows, "top_down"), ORANGE, (0, (6, 2, 1.5, 2)), "^")]
        if with_lv:
            series.append(("LineVul attention", cdf(rows, "linevul"), PURPLE, (0, (3, 1.5)), "D"))
        series.append(("Random order", random_cdf(rows), INK2, (0, (1, 1.5)), None))
        for lab, ys, c, ls, mk in series:
            ax.plot(KS, ys, color=c, lw=1.6 if mk else 1.1, ls=ls, label=lab, marker=mk, markevery=5,
                    markersize=4.0, markerfacecolor="white" if mk in ("s", "D") else c, markeredgecolor=c)
        ax.set_xlim(0, 30); ax.set_ylim(0, 1); ax.set_xlabel("Lines read (k)"); ax.set_title(title, loc="left")
        data[title] = {lab: ys for lab, ys, *_ in series}
    axes[0].set_ylabel("Fixes with a deleted line\namong the first k lines read")
    h, l = axes[1].get_legend_handles_labels()
    fig.legend(h, l, loc="outside lower center", ncol=5, frameon=False)
    out = os.path.join(ROOT, "figures")
    fig.savefig(os.path.join(out, "fig_effort_rene.pdf")); fig.savefig(os.path.join(out, "fig_effort_rene.png"), dpi=200)
    json.dump(data, open(os.path.join(HERE, "fig_effort_rene_data.json"), "w"), indent=1)
    for t, d in data.items():
        if t != "ks":
            print(t, {k: [round(v[1], 3), round(v[3], 3), round(v[10], 3)] for k, v in d.items()})


if __name__ == "__main__":
    main()
