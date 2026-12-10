"""R3-g (post hoc): does statement granularity matter? The paper's slicer registers an `else` branch, each `case` arm
and each whole `for` loop (header and body) as one unit. This check swaps in a finer splitter in which those
constructs are split like `if` and `while` (the `for` condition is the predicate unit, its initializer and update are
separate units, and `else`/`case` bodies are visited statement by statement), and recomputes slice coverage, size and
the slice vs. VM (exact size) comparison on the 714 full-split functions with a sink.
Run with the RP .venv python3. Usage: python3 a7_granularity.py  ->  out/a7_granularity.json"""
import os, sys, json
import numpy as np
HERE = os.path.dirname(os.path.abspath(__file__))
sys.argv = [sys.argv[0], "full"]
sys.path.insert(0, HERE); sys.path.insert(0, os.path.join(HERE, "..", "llm"))
import a1_narrow_sinks as A1  # noqa: E402
import ast_slicer as AS  # noqa: E402
from m2_build import regions  # noqa: E402
from rq1_baselines import changed_lines  # noqa: E402

ORIG = AS._gather_statements


def fine_gather(body_node, code_bytes):
    stmts, pidx = [], {}

    def add(node, pred=False):
        d, u = AS._stmt_def_use(node, code_bytes)
        s = AS._Stmt(len(stmts), node, d, u, pred); stmts.append(s); return s

    def visit(node):
        t = node.type
        if t == "compound_statement":
            for ch in node.children:
                if ch.type not in ("{", "}"):
                    visit(ch)
            return
        if t in ("if_statement", "while_statement", "switch_statement", "do_statement"):
            cond = node.child_by_field_name("condition")
            if cond is not None:
                pidx[(node.start_byte, node.end_byte)] = add(cond, True).sid
            for f in ("consequence", "alternative", "body"):
                ch = node.child_by_field_name(f)
                if ch is not None:
                    visit(ch)
            return
        if t == "else_clause":
            for ch in node.children:
                if ch.is_named:
                    visit(ch)
            return
        if t == "case_statement":
            val = node.child_by_field_name("value")
            for ch in node.children:
                if ch.is_named and (val is None or ch.id != val.id):
                    visit(ch)
            return
        if t == "for_statement":
            cond = node.child_by_field_name("condition")
            head = cond if cond is not None else (node.child_by_field_name("update") or node.child_by_field_name("initializer"))
            if head is not None:
                pidx[(node.start_byte, node.end_byte)] = add(head, True).sid
            for f in ("initializer", "update"):
                ch = node.child_by_field_name(f)
                if ch is not None and ch is not head:
                    add(ch)
            body = node.child_by_field_name("body")
            if body is not None:
                visit(body)
            return
        if t == "labeled_statement":
            for ch in node.children:
                if ch.is_named and ch.type != "statement_identifier":
                    visit(ch)
            return
        add(node)

    visit(body_node)
    return stmts, pidx


def run(gather):
    AS._gather_statements = gather
    out = []
    for j, p in enumerate(A1.pairs_with_meta(A1.load_all_rows(A1.DATA))):
        fb = p["func_before"]; dels, _ = changed_lines(fb.splitlines(), p["func_after"].splitlines())
        if not fb.splitlines() or not dels:
            continue
        reg, _ = regions(fb)
        if not reg:
            continue
        D = set(dels); n = len(fb.splitlines())
        out.append({"cve": p["cve"] or f"_none{j}", "rsr": len(reg["slice"]) / n,
                    "slice": len(set(reg["slice"]) & D) / len(D), "vm": len(set(reg["vm"]) & D) / len(D)})
    AS._gather_statements = ORIG
    return out


def ci(d, groups, level):
    g = {}
    for j, x in enumerate(groups):
        g.setdefault(x, []).append(j)
    idx = [np.array(v) for v in g.values()]; rng = np.random.default_rng(20261202); m = len(idx)
    b = [d[np.concatenate([idx[q] for q in rng.integers(0, m, m)])].mean() for _ in range(5000)]
    a = (1 - level) / 2
    return [float(np.quantile(b, a)), float(np.quantile(b, 1 - a))]


def main():
    res = {}
    for name, g in (("paper", ORIG), ("fine", fine_gather)):
        r = run(g); d = np.array([x["slice"] - x["vm"] for x in r]); cl = [x["cve"] for x in r]
        res[name] = {"n": len(r), "slice_cov": float(np.mean([x["slice"] for x in r])),
                     "slice_rsr": float(np.mean([x["rsr"] for x in r])), "vm_cov": float(np.mean([x["vm"] for x in r])),
                     "diff": float(d.mean()), "ci95": ci(d, cl, .95), "ci90": ci(d, cl, .90)}
        print(name, json.dumps({k: (round(v, 4) if isinstance(v, float) else v) for k, v in res[name].items()}))
    json.dump(res, open(os.path.join(HERE, "out", "a7_granularity.json"), "w"), indent=1)


if __name__ == "__main__":
    main()
