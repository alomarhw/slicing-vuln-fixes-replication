"""A1-A3 of REANALYSIS_PLAN.md: compare the slice with the variable-mention region and the sink window under each
sink set, using cluster-bootstrap CIs and equivalence tests. The workspace code is imported unchanged, and the output
goes to Docs/saner2027_8839e/reanalysis/out/.
Usage: python3 a1_narrow_sinks.py [main|full]"""
import os, sys, json
import numpy as np
from scipy.stats import wilcoxon

WS = os.path.abspath(os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", ".."))
sys.path.insert(0, WS); os.chdir(WS)
import ast_slicer  # noqa: E402
assert ast_slicer._PARSER is not None, "tree-sitter parser missing: slices would silently be whole functions"
from consolidated_study import vuln_pairs, load_all_rows, RQ1_CAP, _is_vuln  # noqa: E402
from rq1_baselines import changed_lines, sink_window, variable_mention_region  # noqa: E402
import rq1_selective_sinks as SEL  # noqa: E402

OUT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "out")
os.makedirs(OUT, exist_ok=True)
POP = sys.argv[1] if len(sys.argv) > 1 else "full"
DATA = {"main": "data/bigvul/sample.jsonl", "full": "data/bigvul_full/test.jsonl"}[POP]
CAP = RQ1_CAP if POP == "main" else 10 ** 9
MARGIN, NBOOT, SEED = 0.05, 5000, 20261202


def pairs_with_meta(rows):
    out = []
    for r in rows:
        fb, fa = r.get("func_before"), r.get("func_after")
        if not _is_vuln(r.get("vul")) or not isinstance(fb, str) or not isinstance(fa, str):
            continue
        if not fa.strip() or fa == fb:
            continue
        out.append({"func_before": fb, "func_after": fa, "cve": r.get("CVE ID") or "",
                    "commit": r.get("commit_id") or "", "project": r.get("project") or ""})
        if len(out) >= CAP:
            break
    ref = vuln_pairs(rows, CAP)
    assert len(ref) == len(out) and all(a["func_before"] == b["func_before"] for a, b in zip(ref, out))
    return out


def stmts_and_crit(fb, crit):
    """(number of statements, sink start lines, line spans of sink statements) under `crit`."""
    code_bytes = fb.encode("utf-8", "replace")
    root = ast_slicer._PARSER.parse(code_bytes).root_node
    body, _ = ast_slicer._find_function_body(root)
    if body is None:
        return 0, set(), set()
    stmts, _ = ast_slicer._gather_statements(body, code_bytes)
    sinks, span = set(), set()
    for s in stmts:
        if crit(s.node, code_bytes):
            sinks.add(s.node.start_point[0])
            span.update(range(s.node.start_point[0], s.node.end_point[0] + 1))
    return len(stmts), sinks, span


def run(pairs):
    recs = []
    for i, pr in enumerate(pairs):
        fb, fa = pr["func_before"], pr["func_after"]
        fbl = fb.splitlines(); n = len(fbl)
        dels, _ = changed_lines(fbl, fa.splitlines())
        if n == 0 or not dels:
            continue
        rec = {"i": i, "cve": pr["cve"], "commit": pr["commit"], "project": pr["project"], "n": n,
               "n_del": len(dels)}
        for name, crit in SEL.VARIANTS.items():
            ast_slicer._is_criterion = crit
            try:
                S = set(int(x) for x in (ast_slicer.semantic_slice_indices(fb) or set()))
            finally:
                ast_slicer._is_criterion = SEL._ORIG_IS_CRITERION
            nst, sinks, span = stmts_and_crit(fb, crit)
            vm, _ = variable_mention_region(fbl, span)
            k = len(S); sw = set()
            if sinks:
                kk = 1; sw = sink_window(n, kk, sinks)   # as Table I (rq1_baselines.py:268)
                while len(sw) < k and kk < n:
                    kk += 1; sw = sink_window(n, kk, sinks)
            # post hoc (Deviation 1): VM trimmed to the slice's size, keeping the lines nearest a sink
            if sinks and len(vm) > k:
                vm_sm = set(sorted(vm, key=lambda li: (min(abs(li - t) for t in sinks), li))[:k])
            else:
                vm_sm = vm
            # Deviation 1b: VM padded or trimmed to exactly |S| lines (pad with the non-VM lines nearest a sink)
            vm_ex = vm_sm
            if sinks and len(vm) < k:
                rest = [li for li in range(n) if li not in vm]
                vm_ex = vm | set(sorted(rest, key=lambda li: (min(abs(li - t) for t in sinks), li))[:k - len(vm)])
            rec[name] = {
                "vmex_cov": len(vm_ex & dels) / len(dels), "vmex_rsr": len(vm_ex) / n,
                "vmsm_cov": len(vm_sm & dels) / len(dels), "vmsm_rsr": len(vm_sm) / n,
                "matched": bool(sinks), "n_stmts": nst, "n_sinks": len(sinks),
                "density": (len(sinks) / nst) if nst else None,
                "slice_cov": len(S & dels) / len(dels), "slice_rsr": k / n,
                "vm_cov": len(vm & dels) / len(dels), "vm_rsr": len(vm) / n,
                "sw_cov": (len(sw & dels) / len(dels)) if sinks else None,
                "sw_rsr": (len(sw) / n) if sinks else None,
            }
        recs.append(rec)
        if (len(recs)) % 100 == 0:
            print(POP, len(recs), "pairs", flush=True)
    return recs


def boot_ci(d, groups, rng, level):
    """Cluster bootstrap of the mean of d over clusters `groups` (None = pairs)."""
    d = np.asarray(d, float)
    if groups is None:
        idx = [np.array([j]) for j in range(len(d))]
    else:
        g = {}
        for j, x in enumerate(groups):
            g.setdefault(x or f"_none{j}", []).append(j)
        idx = [np.array(v) for v in g.values()]
    m = len(idx); means = np.empty(NBOOT)
    for b in range(NBOOT):
        pick = rng.integers(0, m, m)
        sel = np.concatenate([idx[p] for p in pick])
        means[b] = d[sel].mean()
    a = (1 - level) / 2
    return [float(np.quantile(means, a)), float(np.quantile(means, 1 - a))]


def compare(rs, variant, other):
    rs = [r for r in rs if r[variant][other + "_cov"] is not None]
    x = np.array([r[variant]["slice_cov"] for r in rs]); y = np.array([r[variant][other + "_cov"] for r in rs])
    d = x - y; rng = np.random.default_rng(SEED)
    cve = [r["cve"] for r in rs]; com = [r["commit"] for r in rs]
    ci95 = boot_ci(d, cve, rng, 0.95); ci90 = boot_ci(d, cve, rng, 0.90)
    srsr = float(np.mean([r[variant]["slice_rsr"] for r in rs])); orsr = float(np.mean([r[variant][other + "_rsr"] for r in rs]))
    if ci95[0] > 0 and srsr <= orsr + 0.02:
        verdict = "slice better (rule 1)"
    elif MARGIN * -1 <= ci90[0] and ci90[1] <= MARGIN:
        verdict = "equivalent within +-0.05 (rule 2)"
    elif ci95[1] < 0:
        verdict = f"{other} better (rule 3)"
    else:
        verdict = "inconclusive (rule 4)"
    return {
        "n": len(rs), "n_cves": len({c for c in cve if c}), "n_no_cve": sum(1 for c in cve if not c), "n_commits": len({c for c in com if c}),
        "slice_cov": float(x.mean()), "other_cov": float(y.mean()), "slice_rsr": srsr, "other_rsr": orsr,
        "slice_lift": float(x.mean() / srsr) if srsr else None, "other_lift": float(y.mean() / orsr) if orsr else None,
        "mean_diff": float(d.mean()), "ci95_cve": ci95, "ci90_cve": ci90,
        "ci95_pair": boot_ci(d, None, rng, 0.95), "ci95_commit": boot_ci(d, com, rng, 0.95),
        "wilcoxon_p": float(wilcoxon(x, y).pvalue) if np.any(d) else None,
        "verdict": verdict,
    }


def main():
    rows = load_all_rows(DATA)
    pairs = pairs_with_meta(rows)
    cache = os.path.join(OUT, f"a1_records_{POP}.json")
    if os.path.exists(cache):
        recs = json.load(open(cache))
    else:
        recs = run(pairs); json.dump(recs, open(cache, "w"))
    dens = np.array([r["all_sinks"]["density"] for r in recs if r["all_sinks"]["density"] is not None])
    q1 = float(np.quantile(dens, 0.25))
    res = {"population": POP, "n_qualifying_pairs": len(pairs), "n_deletion_pairs": len(recs),
           "sparse_density_cutoff_q1": q1, "margin": MARGIN, "results": {}}
    for v in SEL.VARIANTS:
        matched = [r for r in recs if r[v]["matched"]]
        sparse = [r for r in matched if r["all_sinks"]["density"] is not None and r["all_sinks"]["density"] <= q1]
        res["results"][v] = {
            "match_rate": len(matched) / len(recs),
            "matched_vs_vm": compare(matched, v, "vm"),
            "matched_vs_sink_window": compare(matched, v, "sw"),
            "matched_vs_vm_size_matched": compare(matched, v, "vmsm"),
            "matched_vs_vm_exact_size": compare(matched, v, "vmex"),
            "all_pairs_vs_vm": compare(recs, v, "vm"),
            "sparse_vs_vm_size_matched": compare(sparse, v, "vmsm") if len(sparse) > 20 else None,
            "sparse_vs_vm": compare(sparse, v, "vm") if len(sparse) > 20 else None,
        }
    path = os.path.join(OUT, f"a1_summary_{POP}.json")
    json.dump(res, open(path, "w"), indent=1)
    for v, r in res["results"].items():
        for k in ("all_pairs_vs_vm", "matched_vs_vm", "matched_vs_vm_exact_size", "matched_vs_vm_size_matched", "matched_vs_sink_window", "sparse_vs_vm", "sparse_vs_vm_size_matched"):
            c = r[k]
            if c:
                print(f"{POP:4} {v:9} {k:22} n={c['n']:4} cves={c['n_cves']:4} slice {c['slice_cov']:.3f}@{c['slice_rsr']:.2f} "
                      f"other {c['other_cov']:.3f}@{c['other_rsr']:.2f} d={c['mean_diff']:+.3f} "
                      f"CI95cve[{c['ci95_cve'][0]:+.3f},{c['ci95_cve'][1]:+.3f}] -> {c['verdict']}")


if __name__ == "__main__":
    main()
