"""A2 for RQ3 (REANALYSIS_PLAN.md): Nadeau-Bengio corrected CIs and equivalence (margin +-0.02 F1) for the RQ3
comparisons, from the saved per-split F1 scores. It reads the results only and changes nothing.
Usage: python3 a2_rq3_equivalence.py"""
import json, os
import numpy as np
from scipy import stats

WS = os.path.join(os.path.abspath(os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..")), "results")
OUT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "out")
J, RATIO, M = 150, 0.25, 0.02
TCRIT95, TCRIT90 = stats.t.ppf(0.975, J - 1), stats.t.ppf(0.95, J - 1)


def verdict(mean, se):
    ci95 = (mean - TCRIT95 * se, mean + TCRIT95 * se); ci90 = (mean - TCRIT90 * se, mean + TCRIT90 * se)
    if -M <= ci90[0] and ci90[1] <= M:
        v = "equivalent within +-0.02"
    elif ci95[0] > 0 or ci95[1] < 0:
        v = "different"
    else:
        v = "inconclusive"
    return {"mean_diff": mean, "ci95": ci95, "ci90": ci90, "verdict": v}


def from_folds(a, b):
    d = np.asarray(a) - np.asarray(b)
    se = np.sqrt((1 / J + RATIO) * d.var(ddof=1))
    return verdict(float(d.mean()), float(se))


def from_p(mean, p):
    """Corrected SE recovered from the reported corrected two-sided p (same test, df = J-1)."""
    t = stats.t.ppf(1 - p / 2, J - 1)
    return verdict(mean, abs(mean) / t)


def main():
    res = {}
    for label, path, key in (("random folds", "augmented_results.json", "rq3_aug"),
                             ("CVE-grouped folds", "rq3_grouped_cv.json", "rq3_grouped"),
                             ("project-grouped folds", "rq3_grouped_cv_project.json", "rq3_grouped")):
        R = json.load(open(os.path.join(WS, path)))[key]["representations"]
        f = {k: v["per_fold_f1"] for k, v in R.items()}
        res[label] = {
            "phi slice vs plain slice": from_folds(f["AUG_SLICE"], f["SLICE_TEXT"]),
            "phi whole vs whole text": from_folds(f["AUG_WHOLE"], f["WHOLE_TEXT"]),
            "phi slice vs whole text": from_folds(f["AUG_SLICE"], f["WHOLE_TEXT"]),
            "plain slice vs whole text": from_folds(f["SLICE_TEXT"], f["WHOLE_TEXT"]),
            "phi slice vs phi var-mention (scope)": from_folds(f["AUG_SLICE"], f["AUG_VARMENTION"]),
            "phi whole vs phi slice (scope)": from_folds(f["AUG_WHOLE"], f["AUG_SLICE"]),
        }
    N = json.load(open(os.path.join(WS, "rq3_normalized_tokens.json")))["tests"]
    res["random folds"]["phi slice vs normalized slice text"] = from_p(N["AUG_SLICE_vs_SLICE_TEXT_NORM"]["mean_diff"], N["AUG_SLICE_vs_SLICE_TEXT_NORM"]["nb_p"])
    res["random folds"]["phi whole vs normalized whole text"] = from_p(N["AUG_WHOLE_vs_WHOLE_TEXT_NORM"]["mean_diff"], N["AUG_WHOLE_vs_WHOLE_TEXT_NORM"]["nb_p"])
    json.dump(res, open(os.path.join(OUT, "a2_rq3_summary.json"), "w"), indent=1)
    for lab, comps in res.items():
        print(lab)
        for c, r in comps.items():
            print(f"  {c:40} d={r['mean_diff']:+.3f} CI95[{r['ci95'][0]:+.3f},{r['ci95'][1]:+.3f}] "
                  f"CI90[{r['ci90'][0]:+.3f},{r['ci90'][1]:+.3f}] -> {r['verdict']}")


if __name__ == "__main__":
    main()
