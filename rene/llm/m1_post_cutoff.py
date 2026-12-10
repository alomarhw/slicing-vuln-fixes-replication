"""Count (and collect) C fix pairs committed after the models' training cutoff (June 2026), with the paper's mining
rules (rq1_recent_cves: CVE ID in the message, release commits and test/vendored paths skipped, every changed C
function a pair, duplicates removed). Linux: fix commits from the kernel CNA's vulns repository (CVE -> mainline
sha), since kernel commit messages do not cite CVE IDs. Git only; no project code is run.
Run with the RP .venv python3. Usage: python3 m1_post_cutoff.py"""
import os, sys, json, glob, hashlib, subprocess, collections
WS = os.path.abspath(os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", ".."))
sys.path.insert(0, WS); os.chdir(WS)
import ast_slicer  # noqa: E402
assert ast_slicer._PARSER is not None
import rq1_recent_cves as R  # noqa: E402
from rq1_baselines import changed_lines  # noqa: E402
SINCE = "2026-07-01"
OLD, NEW = os.environ.get("CVE_REPOS", os.path.expanduser("~/tools/cve_repos")), os.environ.get("CVE_REPOS_NEW", os.path.expanduser("~/tools/cve_repos_new"))
OUT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "out"); os.makedirs(OUT, exist_ok=True)


def git(repo, *a):
    return subprocess.run(["git", "-C", repo, *a], capture_output=True, timeout=600).stdout


def ref_of(repo):
    r = git(repo, "symbolic-ref", "-q", "--short", "refs/remotes/origin/HEAD").decode().strip()
    return r or "HEAD"


def pairs_for_commit(repo, name, sha, cves):
    out = []
    files = git(repo, "diff", "--name-only", f"{sha}^", sha).decode().split()
    for path in files:
        if not path.endswith(".c") or R.SKIP_PATH.search(path):
            continue
        before = R.functions(git(repo, "show", f"{sha}^:{path}"))
        after = R.functions(git(repo, "show", f"{sha}:{path}"))
        for fn, fb in before.items():
            fa = after.get(fn)
            if fa is not None and fa != fb:
                out.append({"repo": name, "commit": sha, "cves": cves, "file": path, "function": fn,
                            "func_before": fb, "func_after": fa})
    return out


def cve_commits(repo):
    log = git(repo, "log", ref_of(repo), f"--since={SINCE}", "--no-merges", "-i", "--grep=CVE-20",
              "--format=%H%x1f%cs%x1f%s%x1f%b%x1e").decode("utf-8", "replace")
    for e in log.split("\x1e"):
        p = e.strip().split("\x1f")
        if len(p) < 3 or R.SKIP_SUBJECT.search(p[2]) or p[1] < SINCE:
            continue
        cves = sorted({c.upper() for c in R.CVE_RE.findall(" ".join(p[2:]))})
        if cves:
            yield p[0], cves


def linux_commits(repo, vulns):
    m = collections.defaultdict(set)
    for f in glob.glob(os.path.join(vulns, "cve/published/*/CVE-*.sha1")):
        cve = os.path.basename(f)[:-5]
        for sha in open(f).read().split():
            m[sha].add(cve)
    local = {}
    for line in git(repo, "log", "HEAD", f"--since={SINCE}", "--format=%H %cs").decode().split("\n"):
        if line:
            h, d = line.split()
            local[h] = d
    for sha, cves in m.items():
        full = next((h for h in local if h.startswith(sha)), None) if len(sha) < 40 else (sha if sha in local else None)
        if full and local[full] >= SINCE:
            yield full, sorted(cves)


def main():
    repos = [(os.path.join(OLD, r), r, cve_commits) for r in sorted(os.listdir(OLD))]
    repos += [(os.path.join(NEW, r), r, cve_commits) for r in sorted(os.listdir(NEW))
              if os.path.isdir(os.path.join(NEW, r, ".git")) and r not in ("linux", "vulns")]
    allp, seen, counts = [], set(), {}
    for path, name, fn in repos + [(os.path.join(NEW, "linux"), "linux", None)]:
        if not os.path.isdir(path):
            continue
        commits = list(linux_commits(path, os.path.join(NEW, "vulns")) if name == "linux" else fn(path))
        n0 = len(allp)
        for sha, cves in commits:
            try:
                for p in pairs_for_commit(path, name, sha, cves):
                    h = hashlib.sha1((p["func_before"] + "\0" + p["func_after"]).encode("utf-8", "replace")).hexdigest()
                    if h not in seen:
                        seen.add(h); allp.append(p)
            except Exception as e:  # noqa: BLE001
                print("skip", name, sha[:10], type(e).__name__, flush=True)
        mine = allp[n0:]
        dels = [p for p in mine if changed_lines(p["func_before"].splitlines(), p["func_after"].splitlines())[0]]
        counts[name] = {"fix_commits": len(commits), "pairs": len(mine), "deletion_pairs": len(dels),
                        "cves": len({c for p in dels for c in p["cves"]})}
        print(name, counts[name], flush=True)
        json.dump(counts, open(os.path.join(OUT, "post_cutoff_counts_partial.json"), "w"), indent=1)
    json.dump(allp, open(os.path.join(OUT, "post_cutoff_pairs.json"), "w"))
    tot = {k: sum(v[k] for v in counts.values()) for k in ("fix_commits", "pairs", "deletion_pairs")}
    tot["cves"] = len({c for p in allp if changed_lines(p["func_before"].splitlines(), p["func_after"].splitlines())[0] for c in p["cves"]})
    json.dump({"since": SINCE, "by_repo": counts, "total": tot}, open(os.path.join(OUT, "post_cutoff_counts.json"), "w"), indent=1)
    print("TOTAL", tot)


if __name__ == "__main__":
    main()
