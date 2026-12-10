"""LLM_PLAN.md step 2: apply the caps to the post-cutoff pairs and build the four views (Whole, Slice, VM exact-size,
Window at the slice's size) with the paper's own code. Run with the RP .venv python3 (tree-sitter must load).
Usage: python3 m2_build.py   ->  out/llm_items.json, out/llm_build_summary.json"""
import os, sys, json, random, collections

WS = os.path.abspath(os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", ".."))
HERE = os.path.dirname(os.path.abspath(__file__)); OUT = os.path.join(HERE, "out")
sys.path.insert(0, WS); os.chdir(WS)
import ast_slicer  # noqa: E402
assert ast_slicer._PARSER is not None, "tree-sitter parser missing: slices would silently be whole functions"
from rq1_baselines import changed_lines, sink_window, variable_mention_region  # noqa: E402

SEED, PER_COMMIT, LINUX_MAX, MAX_LINES = 20261204, 5, 200, 1000


def sinks_and_span(fb):
    code = fb.encode("utf-8", "replace")
    body, _ = ast_slicer._find_function_body(ast_slicer._PARSER.parse(code).root_node)
    if body is None:
        return set(), set()
    stmts, _ = ast_slicer._gather_statements(body, code)
    sinks, span = set(), set()
    for s in stmts:
        if ast_slicer._is_criterion(s.node, code):
            sinks.add(s.node.start_point[0]); span.update(range(s.node.start_point[0], s.node.end_point[0] + 1))
    return sinks, span


def regions(fb):
    """Slice, VM exact-size (Deviation 1b) and sink window at the slice's size, as in a1_narrow_sinks.py."""
    fbl = fb.splitlines(); n = len(fbl)
    try:
        S = set(int(x) for x in (ast_slicer.semantic_slice_indices(fb) or set()))
    except Exception:
        S = set()
    sinks, span = sinks_and_span(fb)
    if not sinks or not S:
        return None, sinks
    k = len(S)
    vm, _ = variable_mention_region(fbl, span)
    near = lambda li: (min(abs(li - t) for t in sinks), li)  # noqa: E731
    vm_ex = set(sorted(vm, key=near)[:k]) if len(vm) > k else set(vm)
    if len(vm) < k:
        vm_ex |= set(sorted([li for li in range(n) if li not in vm], key=near)[:k - len(vm)])
    kk = 1; sw = sink_window(n, kk, sinks)
    while len(sw) < k and kk < n:
        kk += 1; sw = sink_window(n, kk, sinks)
    return {"slice": sorted(S), "vm": sorted(vm_ex), "window": sorted(sw)}, sinks


def main():
    pp = os.path.join(OUT, "post_cutoff_pairs.json")
    if os.path.exists(pp):
        P = json.load(open(pp))
    else:  # the package ships it gzipped
        import gzip
        P = json.load(gzip.open(pp + ".gz", "rt"))
    rng = random.Random(SEED)
    cands, n_long = [], 0
    for p in P:
        fbl = p["func_before"].splitlines(); n = len(fbl)
        dels, _ = changed_lines(fbl, p["func_after"].splitlines())
        if not n or not dels:
            continue
        if n > MAX_LINES:
            n_long += 1; continue
        cves = p["cves"]
        if isinstance(cves, str):
            cves = [c.strip(" '\"") for c in cves.strip("[]").split(",") if c.strip()]
        cands.append({**{k: p[k] for k in ("repo", "commit", "file", "function", "func_before")},
                      "cves": sorted(cves), "n": n, "dels": sorted(dels)})
    cands.sort(key=lambda r: (r["repo"], r["commit"], r["file"], r["function"]))
    by_commit = collections.defaultdict(list)
    for r in cands:
        by_commit[(r["repo"], r["commit"])].append(r)
    kept = []
    for (repo, _), rs in sorted(by_commit.items()):
        cap = 1 if repo == "linux" else PER_COMMIT
        kept += rs if len(rs) <= cap else rng.sample(rs, cap)
    linux = [r for r in kept if r["repo"] == "linux"]
    if len(linux) > LINUX_MAX:
        keep = set(id(r) for r in rng.sample(linux, LINUX_MAX))
        kept = [r for r in kept if r["repo"] != "linux" or id(r) in keep]
    items, no_sink = [], []
    for r in kept:
        reg, _ = regions(r["func_before"])
        (items if reg else no_sink).append({**r, **(reg or {})})
    json.dump(items, open(os.path.join(OUT, "llm_items.json"), "w"))
    json.dump(no_sink, open(os.path.join(OUT, "llm_items_no_sink.json"), "w"))
    by_repo = collections.Counter(r["repo"] for r in items)
    summ = {"deletion_pairs_after_dedup": len(cands) + n_long, "excluded_over_1000_lines": n_long,
            "after_caps": len(kept), "no_sink_or_empty_slice": len(no_sink), "items": len(items),
            "cves": len({c for r in items for c in r["cves"]}), "commits": len({(r["repo"], r["commit"]) for r in items}),
            "by_repo": dict(by_repo.most_common()),
            "mean_lines": sum(r["n"] for r in items) / len(items),
            "mean_slice_share": sum(len(r["slice"]) / r["n"] for r in items) / len(items)}
    json.dump(summ, open(os.path.join(OUT, "llm_build_summary.json"), "w"), indent=1)
    print(json.dumps(summ, indent=1))


if __name__ == "__main__":
    main()
