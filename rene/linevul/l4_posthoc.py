"""Post hoc (after seeing l3 results, 2026-12-02): (a) pairs whose deleted lines all lie inside LineVul's 512-token
window; (b) a 'longest line first' order, since LineVul sums token scores per line. Usage: python3 l4_posthoc.py"""
import os, sys, json
import numpy as np
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import l3_compare as C  # noqa: E402  (re-runs l3 and reuses its data and bootstrap)
recs, lv, M = C.recs, C.lv, C.M
M["longest_first"] = []
for r in recs:
    lines = r["func_before"].splitlines()
    order = sorted(range(r["n"]), key=lambda li: (-len(lines[li].strip()), li))
    M["longest_first"].append(C.metrics(order, set(r["dels"]), r["n"]))
inside = [j for j, l in enumerate(lv) if l["dels_beyond_window"] == 0]
res = {"n_inside_window": len(inside), "inside_window": {}, "all_pairs_longest_first": {}}
for name in ("linevul", "sp_whole", "sp_slice", "top_down", "longest_first"):
    res["inside_window"][name] = {k: float(np.mean([M[name][j][k] for j in inside])) for k in ("ifa", "top1", "top3", "top10")}
res["all_pairs_longest_first"] = {k: float(np.mean([x[k] for x in M["longest_first"]])) for k in ("ifa", "top1", "top3", "top10")}
d = np.array([M["linevul"][j]["top10"] - M["sp_whole"][j]["top10"] for j in range(len(recs))])
sel = np.zeros(len(recs), bool); sel[inside] = True
res["inside_window_top10_diff_lv_minus_sp"] = float(d[sel].mean())
d2 = np.array([M["linevul"][j]["top10"] - M["longest_first"][j]["top10"] for j in range(len(recs))], float)
res["all_pairs_top10_lv_minus_longest"] = {"mean": float(d2.mean()), "ci95": C.boot(d2, .95)}
json.dump(res, open(os.path.join(C.OUT, "linevul_posthoc.json"), "w"), indent=1)
print(json.dumps(res, indent=1))
