"""LINEVUL_PLAN.md step 3: reading-order metrics and the fixed decision rules. Usage: python3 l3_compare.py"""
import os, sys, json
import numpy as np
WS = os.path.abspath(os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", ".."))
sys.path.insert(0, WS)
from rq1_inspection_effort import metrics, random_expectation  # noqa: E402
OUT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "out")
NBOOT, SEED = 5000, 20261202
recs = json.load(open(os.path.join(OUT, "recent_pairs.json")))
lv = json.load(open(os.path.join(OUT, "linevul_scores.json")))
assert len(recs) == len(lv)
M = {"linevul": [], "sp_whole": [], "sp_slice": [], "top_down": [], "random": []}
for r, l in zip(recs, lv):
    d, n = set(r["dels"]), r["n"]
    M["linevul"].append(metrics(l["order_linevul"], d, n))
    M["sp_whole"].append(metrics(r["order_sp_whole"], d, n))
    M["sp_slice"].append(metrics(r["order_sp_slice"], d, n))
    M["top_down"].append(metrics(r["order_top_down"], d, n))
    M["random"].append(random_expectation(d, n))
clusters = ["+".join(sorted(r["cves"])) for r in recs]   # a multi-CVE fix commit's CVE set is one cluster
groups = {}
for j, c in enumerate(clusters):
    groups.setdefault(c, []).append(j)
idx = [np.array(v) for v in groups.values()]


def boot(d, level):
    rng = np.random.default_rng(SEED); m = len(idx); out = np.empty(NBOOT)
    for b in range(NBOOT):
        out[b] = d[np.concatenate([idx[p] for p in rng.integers(0, m, m)])].mean()
    a = (1 - level) / 2
    return [float(np.quantile(out, a)), float(np.quantile(out, 1 - a))]


def col(name, k):
    return np.array([x[k] for x in M[name]], float)


def rule(d, margin, better_low):
    """d = linevul - other. For IFA lower is better (better_low=True)."""
    c95, c90 = boot(d, .95), boot(d, .90)
    lv_better = c95[1] < 0 if better_low else c95[0] > 0
    other_better = c95[0] > 0 if better_low else c95[1] < 0
    if lv_better:
        v = "LineVul better"
    elif -margin <= c90[0] and c90[1] <= margin:
        v = "equivalent"
    elif other_better:
        v = "other better"
    else:
        v = "inconclusive"
    return {"mean_diff": float(d.mean()), "ci95": c95, "ci90": c90, "margin": margin, "verdict": v}


summary = {"n_pairs": len(recs), "n_clusters": len(idx), "n_cves": len({c for r in recs for c in r["cves"]}),
           "share_truncated": float(np.mean([l["truncated"] for l in lv])),
           "share_with_deleted_line_beyond_window": float(np.mean([l["dels_beyond_window"] > 0 for l in lv])),
           "share_all_deleted_lines_beyond_window": float(np.mean([l["dels_beyond_window"] == len(r["dels"]) for r, l in zip(recs, lv)])),
           "linevul_predicted_vulnerable": int(sum(l["prob"] > .5 for l in lv)), "orders": {}}
for name in M:
    summary["orders"][name] = {k: float(col(name, k).mean()) for k in ("ifa", "top1", "top3", "top5", "top10", "effort")}
    summary["orders"][name]["ifa_median"] = float(np.median(col(name, "ifa")))
tp = [j for j, l in enumerate(lv) if l["prob"] > .5]
summary["linevul_on_its_predicted_vulnerable"] = {
    "n": len(tp), **{f"{name}_{k}": float(np.mean([M[name][j][k] for j in tp])) if tp else None
                     for name in ("linevul", "sp_whole") for k in ("ifa", "top10")}}
sp_ifa = col("sp_whole", "ifa").mean()
summary["primary"] = {
    "top10": rule(col("linevul", "top10") - col("sp_whole", "top10"), 0.05, False),
    "ifa": rule(col("linevul", "ifa") - col("sp_whole", "ifa"), 0.10 * sp_ifa, True)}
summary["secondary_vs_top_down"] = {
    "top10": rule(col("linevul", "top10") - col("top_down", "top10"), 0.05, False),
    "ifa": rule(col("linevul", "ifa") - col("top_down", "ifa"), 0.10 * col("top_down", "ifa").mean(), True)}
json.dump(summary, open(os.path.join(OUT, "linevul_summary.json"), "w"), indent=1)
print(json.dumps({k: v for k, v in summary.items() if k != "orders"}, indent=1))
for name, v in summary["orders"].items():
    print(f"{name:9} IFA {v['ifa']:6.1f} (median {v['ifa_median']:4.1f})  Top1 {v['top1']:.3f}  Top3 {v['top3']:.3f}  "
          f"Top5 {v['top5']:.3f}  Top10 {v['top10']:.3f}  Effort {v['effort']:.3f}")
