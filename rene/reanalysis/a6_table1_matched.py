"""New Table I for the RENE version: every region at (or, for the sink window, just above) the slice's size, on the
pairs whose function has at least one sink, for the full test split and for the post-2020 fixes. Slice minus region,
cluster bootstrap by CVE set (5,000 resamples, seed 20261202), with project-clustered CIs as a sensitivity check.
Random lines and random window are exact expectations, not draws. Run with the RP .venv python3.
Usage: python3 a6_table1_matched.py   ->  out/a6_table1_matched.json"""
import os, sys, json
import numpy as np
HERE = os.path.dirname(os.path.abspath(__file__))
sys.argv = [sys.argv[0], "full"]
sys.path.insert(0, HERE); sys.path.insert(0, os.path.join(HERE, "..", "llm"))
import a1_narrow_sinks as A1  # noqa: E402  (chdirs into the workspace, asserts tree-sitter)
from m2_build import regions  # noqa: E402
from rq1_baselines import changed_lines  # noqa: E402

NB, SEED, MARGIN = 5000, 20261202, 0.05
REG = ("slice", "random_lines", "random_window", "tail", "window", "vm_all", "vm")


def covs(fb, dels):
    n = len(fb.splitlines()); reg, sinks = regions(fb)
    if not reg:
        return None
    from rq1_baselines import variable_mention_region
    import m2_build as M
    _, span = M.sinks_and_span(fb)
    vm_all, _ = variable_mention_region(fb.splitlines(), span)
    k = len(reg["slice"]); D = set(dels); c = lambda R: len(set(R) & D) / len(D)  # noqa: E731
    win = [len(set(range(s, s + k)) & D) / len(D) for s in range(n - k + 1)]
    return {"n": n, "k": k,
            "cov": {"slice": c(reg["slice"]), "random_lines": k / n, "random_window": float(np.mean(win)),
                    "tail": c(range(n - k, n)), "window": c(reg["window"]), "vm_all": c(vm_all), "vm": c(reg["vm"])},
            "rsr": {"slice": k / n, "random_lines": k / n, "random_window": k / n, "tail": k / n,
                    "window": len(reg["window"]) / n, "vm_all": len(vm_all) / n, "vm": len(reg["vm"]) / n}}


def boot(d, groups, level):
    g = {}
    for j, x in enumerate(groups):
        g.setdefault(x, []).append(j)
    idx = [np.array(v) for v in g.values()]; rng = np.random.default_rng(SEED); m = len(idx)
    b = [d[np.concatenate([idx[p] for p in rng.integers(0, m, m)])].mean() for _ in range(NB)]
    a = (1 - level) / 2
    return [float(np.quantile(b, a)), float(np.quantile(b, 1 - a))]


def table(recs):
    out = {"n": len(recs), "n_cve_clusters": len({r["cve"] for r in recs}),
           "n_projects": len({r["project"] for r in recs}), "regions": {}}
    for k in REG:
        row = {"cov": float(np.mean([r["cov"][k] for r in recs])), "rsr": float(np.mean([r["rsr"][k] for r in recs]))}
        if k != "slice":
            d = np.array([r["cov"]["slice"] - r["cov"][k] for r in recs])
            c95 = boot(d, [r["cve"] for r in recs], .95); c90 = boot(d, [r["cve"] for r in recs], .90)
            v = ("slice better" if c95[0] > 0 else "equivalent" if -MARGIN <= c90[0] and c90[1] <= MARGIN
                 else "region better" if c95[1] < 0 else "inconclusive")
            row.update(diff=float(d.mean()), ci95_cve=c95, ci90_cve=c90, verdict=v,
                       ci95_project=boot(d, [r["project"] for r in recs], .95),
                       ci90_project=boot(d, [r["project"] for r in recs], .90))
        out["regions"][k] = row
    return out


def main():
    rows = A1.load_all_rows(A1.DATA); pairs = A1.pairs_with_meta(rows)
    full = []
    for j, p in enumerate(pairs):
        dels, _ = changed_lines(p["func_before"].splitlines(), p["func_after"].splitlines())
        if not p["func_before"].splitlines() or not dels:
            continue
        c = covs(p["func_before"], dels)
        if c:
            full.append({**c, "cve": p["cve"] or f"_none{j}", "project": p["project"] or "?"})
    recent = []
    for r in json.load(open(os.path.join(HERE, "..", "linevul", "out", "recent_pairs.json"))):
        c = covs(r["func_before"], r["dels"])
        if c:
            recent.append({**c, "cve": "+".join(sorted(r["cves"])), "project": r["repo"]})
    res = {"full_split_matched": table(full), "post2020_matched": table(recent)}
    json.dump(res, open(os.path.join(HERE, "out", "a6_table1_matched.json"), "w"), indent=1)
    for pop, t in res.items():
        print(pop, "n", t["n"], "clusters", t["n_cve_clusters"], "projects", t["n_projects"])
        for k, r in t["regions"].items():
            print("  %-14s cov %.3f rsr %.2f" % (k, r["cov"], r["rsr"]),
                  "" if k == "slice" else "d %+.3f %s 90%s proj95 %s %s" % (
                      r["diff"], [round(x, 3) for x in r["ci95_cve"]], [round(x, 3) for x in r["ci90_cve"]],
                      [round(x, 3) for x in r["ci95_project"]], r["verdict"]))


if __name__ == "__main__":
    main()
