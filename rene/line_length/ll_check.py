"""Post hoc (2026-12-02, PI-approved after the LineVul run): does a trivial 'longest line first' reading order match the
paper's sink-proximity order? BigVul main sample (294), full split (760) and post-2020 fixes (369).
Line length = characters of the stripped line; ties top-down. CIs: cluster bootstrap by CVE, 5,000 resamples.
Run with the RP .venv python3. Usage: python3 ll_check.py"""
import os, sys, json
import numpy as np
HERE = os.path.dirname(os.path.abspath(__file__))
WS = os.path.abspath(os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", ".."))
sys.path.insert(0, WS); os.chdir(WS)
import ast_slicer  # noqa: E402
assert ast_slicer._PARSER is not None
from consolidated_study import vuln_pairs, load_all_rows, RQ1_CAP, _is_vuln  # noqa: E402
from rq1_baselines import changed_lines, DATA_PATH, slice_and_criteria  # noqa: E402
from rq1_inspection_effort import metrics, sink_proximity_order, random_expectation  # noqa: E402
NBOOT, SEED = 5000, 20261202
ORDERS = ("top_down", "sp_slice", "sp_whole", "longest_first", "random")


def with_cve(rows, cap):
    out = []
    for r in rows:
        fb, fa = r.get("func_before"), r.get("func_after")
        if _is_vuln(r.get("vul")) and isinstance(fb, str) and isinstance(fa, str) and fa.strip() and fa != fb:
            out.append({"func_before": fb, "func_after": fa, "cves": [r.get("CVE ID")] if r.get("CVE ID") else []})
            if len(out) >= cap:
                break
    ref = vuln_pairs(rows, cap)
    assert [p["func_before"] for p in ref] == [p["func_before"] for p in out]
    return out


def evaluate(pairs):
    per = []
    for j, p in enumerate(pairs):
        fbl = p["func_before"].splitlines(); n = len(fbl)
        dels = set(p["dels"]) if "dels" in p else changed_lines(fbl, p["func_after"].splitlines())[0]
        if not n or not dels:
            continue
        S, _crit, sinks = slice_and_criteria(p["func_before"])
        ll = sorted(range(n), key=lambda li: (-len(fbl[li].strip()), li))
        per.append({"cluster": "+".join(sorted(p["cves"])) or f"_nocve{j}",
                    "top_down": metrics(list(range(n)), dels, n),
                    "sp_slice": metrics(sink_proximity_order(S, sinks, n), dels, n),
                    "sp_whole": metrics(sink_proximity_order(set(range(n)), sinks, n), dels, n),
                    "longest_first": metrics(ll, dels, n), "random": random_expectation(dels, n)})
    return per


def boot(d, clusters):
    g = {}
    for j, c in enumerate(clusters):
        g.setdefault(c, []).append(j)
    idx = [np.array(v) for v in g.values()]; rng = np.random.default_rng(SEED); m = len(idx)
    out = np.array([d[np.concatenate([idx[p] for p in rng.integers(0, m, m)])].mean() for _ in range(NBOOT)])
    return [float(np.quantile(out, .025)), float(np.quantile(out, .975))]


def summarize(per):
    cl = [r["cluster"] for r in per]
    s = {"n": len(per), "orders": {}}
    for o in ORDERS:
        s["orders"][o] = {k: float(np.mean([r[o][k] for r in per])) for k in ("ifa", "top1", "top3", "top10", "effort")}
        s["orders"][o]["ifa_median"] = float(np.median([r[o]["ifa"] for r in per]))
    s["diffs_longest_minus"] = {}
    for other in ("sp_slice", "sp_whole", "top_down"):
        s["diffs_longest_minus"][other] = {}
        for k in ("top3", "top10", "ifa"):
            d = np.array([r["longest_first"][k] - r[other][k] for r in per], float)
            s["diffs_longest_minus"][other][k] = {"mean": float(d.mean()), "ci95": boot(d, cl)}
    return s


res = {"main_sample": summarize(evaluate(with_cve(load_all_rows(DATA_PATH), RQ1_CAP))),
       "full_split": summarize(evaluate(with_cve(load_all_rows("data/bigvul_full/test.jsonl"), 10 ** 9)))}
recent = json.load(open(os.path.join(HERE, "../linevul/out/recent_pairs.json")))
res["recent_2020"] = summarize(evaluate(recent))
json.dump(res, open(os.path.join(HERE, "ll_summary.json"), "w"), indent=1)
for pop, s in res.items():
    print(f"\n{pop} (n={s['n']})")
    for o, v in s["orders"].items():
        print(f"  {o:13} IFA {v['ifa']:6.1f} (med {v['ifa_median']:4.1f})  Top1 {v['top1']:.3f}  Top3 {v['top3']:.3f}  Top10 {v['top10']:.3f}  Effort {v['effort']:.3f}")
    for other, ds in s["diffs_longest_minus"].items():
        print("  longest -", other, {k: f"{v['mean']:+.3f} [{v['ci95'][0]:+.3f},{v['ci95'][1]:+.3f}]" for k, v in ds.items()})
