"""LLM_PLAN.md step 5: turn the model answers into reading orders, compute Top-k and IFA with the paper's code, and
apply the fixed decision rules (per model; cluster bootstrap by CVE set, 5,000 resamples, seed 20261204).
Usage: python3 m5_score.py results_<id>.jsonl [results_<id2>.jsonl ...]   ->  out/llm_scores.json"""
import os, sys, json
import numpy as np
WS = os.path.abspath(os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", ".."))
sys.path.insert(0, WS)
from rq1_inspection_effort import metrics  # noqa: E402
from m3_requests import MODELS, VIEWS, OUT, shown  # noqa: E402

NBOOT, SEED, MARGIN = 5000, 20261204, 0.05
items = json.load(open(os.path.join(OUT, "llm_items.json")))
ans = {}
for fn in sys.argv[1:]:
    for l in open(os.path.join(OUT, fn)):
        r = json.loads(l); m, v, i = r["custom_id"].split("-"); ans[(m, v, int(i))] = r


def order_of(r, item, view):
    """Ranked shown lines (deduplicated), then the other shown lines top-down, then the hidden lines top-down.
    Returns (order, status, n_dropped_numbers)."""
    if r["type"] != "succeeded":
        return None, r["type"], 0
    if r["stop_reason"] == "refusal":
        return None, "refusal", 0
    try:
        nums = json.loads(r["text"])["lines"]
    except Exception:
        return None, "unparsable:" + str(r["stop_reason"]), 0
    sh, ranked, dropped = shown(item, view), [], 0
    for x in nums[:10]:
        li = x - 1 if isinstance(x, int) else None
        if li in sh and li not in ranked:
            ranked.append(li)
        else:
            dropped += 1
    rest_shown = [li for li in range(item["n"]) if li in sh and li not in ranked]
    hidden = [li for li in range(item["n"]) if li not in sh]
    return ranked + rest_shown + hidden, "ok", dropped


def boot(d, idx, level):
    rng = np.random.default_rng(SEED); m = len(idx); out = np.empty(NBOOT)
    for b in range(NBOOT):
        out[b] = d[np.concatenate([idx[p] for p in rng.integers(0, m, m)])].mean()
    a = (1 - level) / 2
    return [float(np.quantile(out, a)), float(np.quantile(out, 1 - a))]


def rule(d, idx, margin, lower_better=False):
    c95, c90 = boot(d, idx, .95), boot(d, idx, .90)
    slice_better = c95[1] < 0 if lower_better else c95[0] > 0
    other_better = c95[0] > 0 if lower_better else c95[1] < 0
    v = ("slice better" if slice_better else "equivalent" if -margin <= c90[0] and c90[1] <= margin
         else "other better" if other_better else "inconclusive")
    return {"mean_diff": float(d.mean()), "ci95": c95, "ci90": c90, "margin": margin, "verdict": v}


summary = {}
for m in MODELS:
    ids = sorted({i for (mm, v, i) in ans if mm == m})
    per, status, dropped = {}, {v: {} for v in VIEWS}, {v: 0 for v in VIEWS}
    for i in ids:
        row = {}
        for v in VIEWS:
            if (m, v, i) not in ans:
                row = None; break
            o, st, dr = order_of(ans[(m, v, i)], items[i], v)
            status[v][st] = status[v].get(st, 0) + 1; dropped[v] += dr
            row[v] = metrics(o, set(items[i]["dels"]), items[i]["n"]) if o else None
        if row and all(row[v] for v in VIEWS):
            per[i] = row
    keep = sorted(per)
    groups = {}
    for j, i in enumerate(keep):
        groups.setdefault("+".join(items[i]["cves"]) or f"_none{i}", []).append(j)
    idx = [np.array(g) for g in groups.values()]
    col = lambda v, k: np.array([per[i][v][k] for i in keep], float)  # noqa: E731
    res = {"n_items_answered": len(ids), "n_paired": len(keep), "n_clusters": len(idx), "status": status,
           "out_of_view_or_repeated_numbers_dropped": dropped,
           "means": {v: {k: float(col(v, k).mean()) for k in ("top1", "top3", "top5", "top10", "ifa")} for v in VIEWS},
           "comparisons": {}}
    if len(keep) >= 5:
        for other in ("whole", "vm", "window"):
            res["comparisons"][f"slice_vs_{other}"] = {
                "top5": rule(col("slice", "top5") - col(other, "top5"), idx, MARGIN),
                "top1": rule(col("slice", "top1") - col(other, "top1"), idx, MARGIN),
                "top10": rule(col("slice", "top10") - col(other, "top10"), idx, MARGIN),
                "ifa": rule(col("slice", "ifa") - col(other, "ifa"), idx, float("nan"), lower_better=True)}
    summary[m] = res
json.dump(summary, open(os.path.join(OUT, "llm_scores.json"), "w"), indent=1)
for m, r in summary.items():
    print(m, "paired", r["n_paired"], "of", r["n_items_answered"], "status", r["status"])
    for v in VIEWS:
        print("  ", v, {k: round(x, 3) for k, x in r["means"][v].items()})
    for c, d in r["comparisons"].items():
        print("  ", c, "top5", round(d["top5"]["mean_diff"], 3), [round(x, 3) for x in d["top5"]["ci95"]],
              d["top5"]["verdict"])
