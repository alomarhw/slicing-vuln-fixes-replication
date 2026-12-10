"""Post hoc check for the RENE introduction: slice vs. VM at exactly the slice's size (Deviation 1b) and vs. the sink
window on the 369 post-2020 deletion pairs, cluster bootstrap by CVE set (5,000 resamples, seed 20261202).
Run with the RP .venv python3. Usage: python3 a5_recent_equal_size.py"""
import os, sys, json
import numpy as np
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "..", "llm"))
from m2_build import regions  # noqa: E402  (imports the workspace slicer, asserts tree-sitter)
recs = json.load(open(os.path.join(HERE, "..", "linevul", "out", "recent_pairs.json")))
rows = []
for r in recs:
    reg, _ = regions(r["func_before"])
    if not reg:
        continue
    D = set(r["dels"]); cov = lambda k: len(set(reg[k]) & D) / len(D)  # noqa: E731
    rows.append({"cl": "+".join(sorted(r["cves"])), "slice": cov("slice"), "vm": cov("vm"), "window": cov("window"),
                 "rsr": len(reg["slice"]) / r["n"]})
g = {}
for j, x in enumerate(rows):
    g.setdefault(x["cl"], []).append(j)
idx = [np.array(v) for v in g.values()]


def ci(d, level):
    rng = np.random.default_rng(20261202); m = len(idx)
    b = [d[np.concatenate([idx[p] for p in rng.integers(0, m, m)])].mean() for _ in range(5000)]
    a = (1 - level) / 2
    return [float(np.quantile(b, a)), float(np.quantile(b, 1 - a))]


out = {"n_pairs": len(rows), "n_clusters": len(idx), "of": len(recs),
       "means": {k: float(np.mean([x[k] for x in rows])) for k in ("slice", "vm", "window", "rsr")}}
for o in ("vm", "window"):
    d = np.array([x["slice"] - x[o] for x in rows])
    c95, c90 = ci(d, .95), ci(d, .90)
    v = ("slice better" if c95[0] > 0 else "equivalent" if -.05 <= c90[0] and c90[1] <= .05
         else "other better" if c95[1] < 0 else "inconclusive")
    out["slice_vs_" + o] = {"mean": float(d.mean()), "ci95": c95, "ci90": c90, "verdict": v}
json.dump(out, open(os.path.join(HERE, "out", "a5_recent_equal_size.json"), "w"), indent=1)
print(json.dumps(out, indent=1))
