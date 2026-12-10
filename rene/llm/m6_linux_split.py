"""Top-5 of the slice minus the whole function, separately on the Linux fixes and on the others (Section V, RQ1c).
Usage: python3 m6_linux_split.py   ->  out/llm_linux_split.json
Imports m5_score.py, which rescores the shipped answers (and rewrites out/llm_scores.json with identical content)."""
import os, sys, json
import numpy as np
HERE = os.path.dirname(os.path.abspath(__file__))
sys.argv = ["m5_score.py", "results_msgbatch_015dMttaUGdooNL8yJR1n2M2.jsonl", "results_msgbatch_01VpbbrYGmWEoMK8mpxp1Sq6.jsonl"]
import m5_score as M  # noqa: E402

res = {}
for m in M.MODELS:
    rows = {"linux": [], "other": []}
    for i, it in enumerate(M.items):
        if not all((m, v, i) in M.ans for v in ("slice", "whole")):
            continue
        t = {}
        for v in ("slice", "whole"):
            o, _, _ = M.order_of(M.ans[(m, v, i)], it, v)
            t[v] = M.metrics(o, set(it["dels"]), it["n"])["top5"] if o else None
        if None not in t.values():
            rows["linux" if it["repo"] == "linux" else "other"].append(t["slice"] - t["whole"])
    res[m] = {k: {"n": len(d), "top5_slice_minus_whole": float(np.mean(d))} for k, d in rows.items()}
json.dump(res, open(os.path.join(HERE, "out", "llm_linux_split.json"), "w"), indent=1)
print(json.dumps(res, indent=1))
