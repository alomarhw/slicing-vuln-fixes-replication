"""A8: within-split uncertainty for RQ2's held-out matching MCC (RENE_PLAN.md item "within-split CI for RQ2's MCC").

Reuses a4's items, 20 CVE-disjoint splits, scoring and rule B unchanged. In each split, the test fixes are resampled
by CVE group (a fix's vulnerable and patched queries stay together; a fix with no CVE ID is its own group), 2,000
times. The 'best' threshold is re-chosen in every resample, as the paper chooses it on the test queries; 'fixed_0.5'
keeps tau = 0.5.

Outputs per split a 95% percentile CI, and a pooled CI for the mean MCC over the 20 splits: replicate b resamples the
test groups of every split (independent seeds) and averages the 20 MCCs.

Decision rule (stated before running):
  phi: pooled CI excludes 0 and upper <= 0.15 -> "slightly above chance" stands, report the CI;
       pooled CI includes 0 -> "not distinguishable from chance"; upper > 0.15 -> weaken "near chance".
  srcSlice: pooled CI includes 0 -> "at chance" stands.
Usage: .venv/bin/python3 a8_rq2_mcc_ci.py
"""
import os, sys, json, random
import numpy as np

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import a4_rq2_cve_split as A4  # noqa: E402  (chdirs into the #8839E workspace and loads augmented_study)

A = A4.A
OUT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "out")
B = 2000


def split_scores(items, seed, cves):
    rng = random.Random(seed); cs = cves[:]; rng.shuffle(cs)
    dbc = set(cs[:int(round(len(cs) * A.RQ2_TRAIN_FRAC))])
    db = [it for it in items if it["grp"] in dbc]; test = [it for it in items if it["grp"] not in dbc]
    cdb = [d for d in db if d["coarse_ok"]]; ct = [t for t in test if t["coarse_ok"]]
    res = {}
    for name, t_items, sc in (
            ("coarse", ct, A4.scored(cdb, ct, "coarse_fb", "coarse_delta", "coarse_fb", "coarse_fa_all")),
            ("phi", test, A4.scored(db, test, "aug_fb_whole", "aug_delta", "aug_fb_whole", "aug_fa_whole"))):
        assert len(sc) == 2 * len(t_items)
        groups = {}
        for i, t in enumerate(t_items):           # scored() emits the two queries of test item i at 2i, 2i+1
            groups.setdefault(t["grp"], []).extend([sc[2 * i], sc[2 * i + 1]])
        res[name] = groups                          # {group id: its queries}
    return res


def chosen(sc, which):
    if which == "fixed_0.5":
        return A4.rule_b(sc, 0.5)
    return max((A4.rule_b(sc, t) for t in A4.TAUS), key=lambda d: d["F1"])


def mcc(sc, which):
    return chosen(sc, which)["MCC"]


def main():
    items = A4.build_items()
    for j, it in enumerate(items):
        it["grp"] = it["cve"] or f"_nocve{j}"
    cves = sorted({it["grp"] for it in items})
    splits = [split_scores(items, s, cves) for s in A4.SEEDS]
    out = {"n_pairs": len(items), "n_groups": len(cves), "B": B, "arms": {}}
    for arm in ("coarse", "phi"):
        out["arms"][arm] = {}
        for which in ("best", "fixed_0.5"):
            point, per_split, boot = [], [], np.zeros((B, len(splits)))
            for k, sp in enumerate(splits):
                g = list(sp[arm].values())
                point.append(mcc([q for grp in g for q in grp], which))
                rng = np.random.default_rng(20261209 + 1000 * k)
                for b in range(B):
                    pick = rng.integers(0, len(g), len(g))
                    boot[b, k] = mcc([q for i in pick for q in g[i]], which)
                lo, hi = np.quantile(boot[:, k], [.025, .975])
                per_split.append({"seed": k, "mcc": point[-1], "lo": float(lo), "hi": float(hi),
                                  "n_test_groups": len(g)})
            # Pooled: one resample of ALL groups per replicate, applied to every split, because the same CVE sits
            # in the test set of many splits (independent per-split resampling would understate the variance).
            rng = np.random.default_rng(20261209)
            pooled = np.zeros(B); pooled_ba = np.zeros(B)
            for b in range(B):
                cnt = np.bincount(rng.integers(0, len(cves), len(cves)), minlength=len(cves))
                w = dict(zip(cves, cnt))
                vals = []
                for sp in splits:
                    q = [x for gid, qs in sp[arm].items() for _ in range(w[gid]) for x in qs]
                    vals.append(chosen(q, which))
                pooled[b] = np.mean([v["MCC"] for v in vals]); pooled_ba[b] = np.mean([v["BA"] for v in vals])
            out["arms"][arm][which] = {
                "mean_mcc": float(np.mean(point)),
                "pooled_ci95_shared_resample": [float(np.quantile(pooled, .025)), float(np.quantile(pooled, .975))],
                "mean_ba": float(np.mean([chosen([q for grp in sp[arm].values() for q in grp], which)["BA"]
                                          for sp in splits])),
                "ba_pooled_ci95_shared_resample": [float(np.quantile(pooled_ba, .025)),
                                                   float(np.quantile(pooled_ba, .975))],
                "splits_ci_excludes_0_above": sum(p["lo"] > 0 for p in per_split),
                "splits_ci_excludes_0_below": sum(p["hi"] < 0 for p in per_split),
                "median_split_ci_width": float(np.median([p["hi"] - p["lo"] for p in per_split])),
                "per_split": per_split}
    phi = out["arms"]["phi"]["best"]["pooled_ci95_shared_resample"]; co = out["arms"]["coarse"]["best"]["pooled_ci95_shared_resample"]
    if phi[0] > 0 and phi[1] <= 0.15:
        r_phi = "phi: 'slightly above chance' stands; report pooled CI"
    elif phi[0] <= 0:
        r_phi = "phi: rewrite as 'not distinguishable from chance'"
    else:
        r_phi = "phi: upper > 0.15, weaken 'near chance'"
    r_co = "srcSlice: 'at chance' stands" if co[0] <= 0 <= co[1] else "srcSlice: CI excludes 0, revisit"
    out["rule"] = [r_phi, r_co]
    json.dump(out, open(os.path.join(OUT, "a8_rq2_mcc_ci.json"), "w"), indent=1)
    for arm in ("coarse", "phi"):
        for which in ("best", "fixed_0.5"):
            d = out["arms"][arm][which]
            print(f"{arm:6} {which:9} mean MCC {d['mean_mcc']:+.3f} pooled 95% CI [{d["pooled_ci95_shared_resample"][0]:+.3f}, "
                  f"{d["pooled_ci95_shared_resample"][1]:+.3f}]  BA {d['mean_ba']:.3f} [{d['ba_pooled_ci95_shared_resample'][0]:.3f}, {d['ba_pooled_ci95_shared_resample'][1]:.3f}]  splits CI>0: {d['splits_ci_excludes_0_above']}/20  CI<0: "
                  f"{d['splits_ci_excludes_0_below']}/20  median split CI width {d['median_split_ci_width']:.3f}")
    print(*out["rule"], sep="\n")


if __name__ == "__main__":
    main()
