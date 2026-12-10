"""RENE Fig. 1 (v2, 2026-12-09, replaces the coverage-vs-RSR scatter): one row per region, every region cut to the slice's size, x = share of the fix's deleted
lines it covers. Filled = BigVul test split (714), hollow = fixes since 2020 (368). The gap to the slice, with its
95% CI (cluster bootstrap by CVE), is printed at the right. Values come from a6_table1_matched.json only.
Usage: python3 make_fig_overview.py  ->  paper/figures/fig_overview.pdf"""
import os, json
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402

HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.dirname(os.path.dirname(HERE))
D = json.load(open(os.path.join(ROOT, "rene", "reanalysis", "out", "a6_table1_matched.json")))
BLUE, ORANGE, AQUA, INK, INK2, GRID = "#2a78d6", "#eb6834", "#1baf7a", "#1f1e1c", "#52514e", "#d9d8d4"
plt.rcParams.update({
    "font.family": "sans-serif", "font.sans-serif": ["DejaVu Sans", "Arial"], "font.size": 7,
    "axes.labelsize": 7, "xtick.labelsize": 6.5, "ytick.labelsize": 7, "legend.fontsize": 6.5,
    "axes.spines.top": False, "axes.spines.right": False, "axes.spines.left": False, "axes.edgecolor": INK2,
    "axes.linewidth": 0.6, "xtick.color": INK2, "ytick.color": INK, "axes.grid": True, "axes.grid.axis": "x",
    "grid.color": GRID, "grid.linewidth": 0.5, "axes.axisbelow": True, "savefig.bbox": "tight",
    "savefig.pad_inches": 0.02, "pdf.fonttype": 42})
ROWS = [("slice", "Backward slice", BLUE), ("vm", "VM region", AQUA), ("random_window", "Random window", ORANGE),
        ("tail", "Last lines", ORANGE), ("random_lines", "Random lines", ORANGE)]


def main():
    full, recent = D["full_split_matched"]["regions"], D["post2020_matched"]["regions"]
    fig, ax = plt.subplots(figsize=(3.4, 1.9), constrained_layout=True)
    n = len(ROWS)
    for i, (k, lab, c) in enumerate(ROWS):
        y = n - 1 - i
        a, b = full[k]["cov"], recent[k]["cov"]
        ax.plot([a, b], [y, y], color=c, lw=1.2, alpha=0.45, zorder=2)
        ax.scatter(a, y, s=34, color=c, zorder=3, label="BigVul test split (714)" if i == 0 else None)
        ax.scatter(b, y, s=34, facecolors="white", edgecolors=c, linewidths=1.1, zorder=3,
                   label="Fixed since 2020 (368)" if i == 0 else None)
        if k != "slice":
            d, (lo, hi) = full[k]["diff"], full[k]["ci95_cve"]
            ax.text(1.0, y, f"{d:+.2f} [{lo:+.2f}, {hi:+.2f}]".replace("-", "\u2212"), transform=ax.get_yaxis_transform(),
                    ha="left", va="center", fontsize=6.3, color=INK2)
    ax.text(1.0, n - 1, "slice minus region\n(BigVul, 95% CI)", transform=ax.get_yaxis_transform(), ha="left", va="center",
            fontsize=6.3, color=INK2, style="italic")
    ax.set_yticks(range(n)); ax.set_yticklabels([r[1] for r in ROWS][::-1]); ax.tick_params(axis="y", length=0)
    ax.set_ylim(-0.6, n - 0.4); ax.set_xlim(0.5, 0.95)
    ax.set_xlabel("Share of the fix's deleted lines covered")
    fig.legend(loc="outside upper center", ncol=2, frameon=False, handletextpad=0.2, columnspacing=1.2)
    out = os.path.join(ROOT, "figures")
    fig.savefig(os.path.join(out, "fig_overview.pdf")); fig.savefig(os.path.join(out, "fig_overview.png"), dpi=220)


if __name__ == "__main__":
    main()
