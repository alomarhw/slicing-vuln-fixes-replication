"""A4 of REANALYSIS_PLAN.md: RQ2 held-out signature matching (Test B, dual rule) with CVE-disjoint database/test
splits over 20 seeds. It reuses augmented_study's feature functions and matching rule unchanged.
Usage: python3 a4_rq2_cve_split.py"""
import os, sys, json, random
import numpy as np

WS = os.path.abspath(os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", ".."))
sys.path.insert(0, WS); os.chdir(WS)
import ast_slicer  # noqa: E402
assert ast_slicer._PARSER is not None
import augmented_study as A  # noqa: E402

OUT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "out")
os.makedirs(OUT, exist_ok=True)
TAUS = [0.3, 0.4, 0.5, 0.6, 0.7, 0.8]
SEEDS = range(20)


def build_items():
    rows = A.load_rows()
    pairs = [r for r in rows if A._is_vuln(r.get("vul")) and isinstance(r.get("func_before"), str)
             and isinstance(r.get("func_after"), str) and r["func_after"].strip()
             and r["func_after"] != r["func_before"]][:A.RQ2_CAP]
    items = []
    for r in pairs:
        fb, fa = r["func_before"], r["func_after"]
        fbl, fal = fb.splitlines(), fa.splitlines()
        if not fbl or not fal:
            continue
        try:
            dell, addl = A.changed_lines(fbl, fal)
            vra = A.idents_in_lines(fal, addl)
        except Exception:
            continue
        pb, pa = A.coarse_profiles(fb), A.coarse_profiles(fa)
        ok = pb is not None and pa is not None
        it = {"cve": r.get("CVE ID") or "", "coarse_ok": ok}
        if ok:
            it["coarse_fb"] = A.coarse_feats(pb); it["coarse_fa_all"] = A.coarse_feats(pa)
            it["coarse_delta"] = A.coarse_feats(pa, vra) - it["coarse_fb"]
        it["aug_fb_whole"] = A.aug_whole(fb); it["aug_fa_whole"] = A.aug_whole(fa)
        it["aug_delta"] = A.aug_slice(fa) - A.aug_slice(fb)
        items.append(it)
    return items


def scored(db, test, vk, dk, qv, qp):
    sigs = [(d[vk], d[dk]) for d in db]
    out = []
    for t in test:
        for q, lbl in ((t[qv], 1), (t[qp], 0)):
            bv, bd = 0.0, set()
            for s, d in sigs:
                c = A.containment(s, q)
                if c > bv:
                    bv, bd = c, d
            out.append((lbl, bv, A.containment(bd, q) if bd else 0.0))
    return out


def rule_b(sc, tau):
    tp = fp = fn = tn = 0
    for lbl, sv, sp in sc:
        f = sv >= tau and sp < tau
        if lbl:
            tp += f; fn += not f
        else:
            fp += f; tn += not f
    P = tp / (tp + fp) if tp + fp else 0.0; R = tp / (tp + fn) if tp + fn else 0.0
    F1 = 2 * P * R / (P + R) if P + R else 0.0
    tpr = R; tnr = tn / (tn + fp) if tn + fp else 0.0
    den = ((tp + fp) * (tp + fn) * (tn + fp) * (tn + fn)) ** 0.5
    return {"tau": tau, "F1": F1, "BA": (tpr + tnr) / 2, "MCC": (tp * tn - fp * fn) / den if den else 0.0}


def arms(db, test):
    res = {}
    cdb = [d for d in db if d["coarse_ok"]]; ct = [t for t in test if t["coarse_ok"]]
    for name, sc in (("coarse", scored(cdb, ct, "coarse_fb", "coarse_delta", "coarse_fb", "coarse_fa_all")),
                     ("phi", scored(db, test, "aug_fb_whole", "aug_delta", "aug_fb_whole", "aug_fa_whole"))):
        allt = [rule_b(sc, t) for t in TAUS]
        res[name] = {"best": max(allt, key=lambda d: d["F1"]), "fixed_0.5": allt[TAUS.index(0.5)],
                     "n_queries": len(sc)}
    return res


def main():
    items = build_items()
    n = len(items); ndb = max(1, min(n - 1, int(round(n * A.RQ2_TRAIN_FRAC))))
    db_cves = {it["cve"] for it in items[:ndb] if it["cve"]}; te_cves = {it["cve"] for it in items[ndb:] if it["cve"]}
    straddle = db_cves & te_cves
    leaked_test_pairs = sum(1 for it in items[ndb:] if it["cve"] in db_cves)
    original = arms(items[:ndb], items[ndb:])
    for j, it in enumerate(items):       # a pair without a CVE ID is its own group
        it["grp"] = it["cve"] or f"_nocve{j}"
    cves = sorted({it["grp"] for it in items})
    runs = []
    for seed in SEEDS:
        rng = random.Random(seed); cs = cves[:]; rng.shuffle(cs)
        dbc = set(cs[:int(round(len(cs) * A.RQ2_TRAIN_FRAC))])
        runs.append(arms([it for it in items if it["grp"] in dbc], [it for it in items if it["grp"] not in dbc]))

    def agg(arm, which, m):
        v = np.array([r[arm][which][m] for r in runs])
        return {"mean": float(v.mean()), "min": float(v.min()), "max": float(v.max()), "n_positive": int((v > 0).sum()),
                "p2.5": float(np.quantile(v, .025)), "p97.5": float(np.quantile(v, .975))}

    summary = {
        "n_pairs": n, "n_cves": len({it["cve"] for it in items if it["cve"]}), "n_pairs_no_cve": sum(1 for it in items if not it["cve"]), "positional_split": {
            "db_pairs": ndb, "test_pairs": n - ndb, "cves_in_both": len(straddle),
            "test_pairs_whose_cve_is_in_db": leaked_test_pairs, "results": original},
        "cve_disjoint_20_seeds": {arm: {w: {m: agg(arm, w, m) for m in ("F1", "BA", "MCC")}
                                        for w in ("best", "fixed_0.5")} for arm in ("coarse", "phi")},
    }
    mm = [summary["cve_disjoint_20_seeds"][a][w]["MCC"]["mean"] for a in ("coarse", "phi") for w in ("best", "fixed_0.5")]
    summary["rule"] = "RQ2 'at chance' stands" if all(abs(x) <= 0.10 for x in mm) else "RQ2 must be rewritten"
    json.dump(summary, open(os.path.join(OUT, "a4_rq2_summary.json"), "w"), indent=1)
    print(json.dumps({k: summary[k] for k in ("n_pairs", "n_cves", "rule")}, indent=1))
    ps = summary["positional_split"]
    print("positional split: CVEs in both =", ps["cves_in_both"], "| test pairs leaked =", ps["test_pairs_whose_cve_is_in_db"],
          "of", ps["test_pairs"])
    for arm in ("coarse", "phi"):
        o = original[arm]["best"]
        print(f"  original {arm:6} best tau={o['tau']} F1={o['F1']:.2f} BA={o['BA']:.2f} MCC={o['MCC']:.2f}")
        for w in ("best", "fixed_0.5"):
            g = summary["cve_disjoint_20_seeds"][arm][w]
            print(f"  disjoint {arm:6} {w:9} F1={g['F1']['mean']:.2f} BA={g['BA']['mean']:.2f} "
                  f"[{g['BA']['p2.5']:.2f},{g['BA']['p97.5']:.2f}] MCC={g['MCC']['mean']:+.3f} "
                  f"[{g['MCC']['p2.5']:+.2f},{g['MCC']['p97.5']:+.2f}]")


if __name__ == "__main__":
    main()
