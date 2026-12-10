"""A9: duplicate functions and slices in the RQ2 detection set (2,500 BigVul functions, 1:4).
Rebuilds the detection set with the unchanged augmented_study.build_detection_set and counts groups of identical
texts (whitespace-normalized), for whole functions and for slice texts, and groups whose labels disagree.
Run with system python3 (the .venv_codebert lacks tree_sitter_c, which would make every slice the whole function).
Usage: python3 a9_rq2_duplicates.py"""
import collections, json, os, re, sys

WS = os.path.abspath(os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", ".."))
OUT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "out", "a9_rq2_duplicates.json")


def groups(texts, labels):
    norm = lambda t: re.sub(r"\s+", " ", t).strip()
    by = collections.defaultdict(list)
    for t, l in zip(texts, labels):
        by[norm(t)].append(l)
    dup = {k: v for k, v in by.items() if len(v) > 1}
    return {"items_in_duplicate_groups": sum(len(v) for v in dup.values()), "groups": len(dup),
            "conflicting_label_groups": [{"text": k[:80], "labels": dict(collections.Counter(v))}
                                         for k, v in dup.items() if len(set(v)) > 1]}


def main():
    sys.path.insert(0, WS); sys.argv = ["a9"]; os.chdir(WS)
    import augmented_study as A  # noqa: PLC0415
    codes, labels = A.build_detection_set(A.load_rows())
    res = {"n": len(codes), "positives": sum(labels), "functions": groups(codes, labels),
           "slices": groups([A.slice_text(c) for c in codes], labels), "slice_failures": dict(A._fail)}
    os.makedirs(os.path.dirname(OUT), exist_ok=True)
    json.dump(res, open(OUT, "w"), indent=1)
    print(json.dumps(res, indent=1))


if __name__ == "__main__":
    main()
