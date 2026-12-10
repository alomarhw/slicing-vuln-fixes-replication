"""LINEVUL_PLAN.md step 1: re-mine the post-2020 pairs with the workspace's own code, check them against the stored
pair list, and record each deletion pair's deleted lines and the paper's reading orders.
Run with the RP .venv python3 (tree-sitter must load). Usage: python3 l1_prepare.py"""
import os, sys, json, hashlib
WS = os.path.abspath(os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", ".."))
REPOS = os.environ.get("CVE_REPOS", os.path.expanduser("~/tools/cve_repos"))
sys.path.insert(0, WS); os.chdir(WS)
import ast_slicer  # noqa: E402
assert ast_slicer._PARSER is not None
import rq1_recent_cves as R  # noqa: E402
from rq1_baselines import changed_lines, slice_and_criteria  # noqa: E402
from rq1_inspection_effort import sink_proximity_order  # noqa: E402

OUT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "out"); os.makedirs(OUT, exist_ok=True)
pairs, seen = [], set()
for repo in sorted(os.listdir(REPOS)):
    for p in R.mine(os.path.join(REPOS, repo)):
        h = hashlib.sha1((p["func_before"] + "\0" + p["func_after"]).encode("utf-8", "replace")).hexdigest()
        if h not in seen:
            seen.add(h); pairs.append(p)
pairs.sort(key=lambda p: (p["repo"], p["commit"], p["file"], p["function"]))
stored = [json.loads(l) for l in open(os.path.join(WS, "results/rq1_recent_cves_pairs.jsonl"))]
key = lambda p: (p["repo"], p["commit"], p["file"], p["function"])  # noqa: E731
assert [key(p) for p in pairs] == [key(p) for p in stored], "re-mined pairs differ from the stored list"
recs = []
for p in pairs:
    fbl = p["func_before"].splitlines(); n = len(fbl)
    dels, _ = changed_lines(fbl, p["func_after"].splitlines())
    if not n or not dels:
        continue
    S, crit, sinks = slice_and_criteria(p["func_before"])
    recs.append({"repo": p["repo"], "commit": p["commit"], "cves": p["cves"], "file": p["file"],
                 "function": p["function"], "func_before": p["func_before"], "n": n, "dels": sorted(dels),
                 "order_top_down": list(range(n)),
                 "order_sp_whole": sink_proximity_order(set(range(n)), sinks, n),
                 "order_sp_slice": sink_proximity_order(S, sinks, n)})
json.dump(recs, open(os.path.join(OUT, "recent_pairs.json"), "w"))
print(len(pairs), "pairs,", len(recs), "deletion pairs,", len({c for r in recs for c in r["cves"]}), "CVEs")
