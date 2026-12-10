#!/usr/bin/env python3
"""Rerun every CPU step of the RENE analyses in dependency order, from the shipped inputs.

Run from the repository root with the main venv, after fetch_data.py:   .venv/bin/python3 rene/run_rene.py
Each step overwrites its shipped output; `git status` afterwards shows any output that changed.

Not run here (they need something besides a CPU; their outputs are shipped):
  rene/llm/m1_post_cutoff.py   local git clones of 30 C projects (CVE_REPOS, CVE_REPOS_NEW) -> out/post_cutoff_pairs.json.gz
  rene/llm/m3_requests.py, m4_batch.py   paid Anthropic API calls (ANTHROPIC_API_KEY) -> out/results_msgbatch_*.jsonl
  rene/linevul/l2_score.py     the published LineVul checkpoint in linevul_dl/ckpt/ -> out/linevul_scores.json
"""
import os, subprocess, sys

HERE = os.path.dirname(os.path.abspath(__file__))
PY = sys.executable
BATCHES = ["results_msgbatch_015dMttaUGdooNL8yJR1n2M2.jsonl", "results_msgbatch_01VpbbrYGmWEoMK8mpxp1Sq6.jsonl"]
STEPS = [
    ("linevul", ["l1_prepare.py"]),            # recent fixes from results/rq1_recent_cves_pairs.jsonl
    ("reanalysis", ["a1_narrow_sinks.py"]), ("reanalysis", ["a1_narrow_sinks.py", "full"]),
    ("reanalysis", ["a2_rq3_equivalence.py"]), ("reanalysis", ["a4_rq2_cve_split.py"]),
    ("reanalysis", ["a5_recent_equal_size.py"]), ("reanalysis", ["a6_table1_matched.py"]),
    ("reanalysis", ["a7_granularity.py"]), ("reanalysis", ["a8_rq2_mcc_ci.py"]),
    ("reanalysis", ["a9_rq2_duplicates.py"]),
    ("linevul", ["l3_compare.py"]), ("linevul", ["l4_posthoc.py"]),
    ("line_length", ["ll_check.py"]),
    ("llm", ["m2_build.py"]), ("llm", ["m5_score.py"] + BATCHES), ("llm", ["m6_linux_split.py"]),
    ("figures", ["make_fig_overview.py"]), ("figures", ["make_fig_effort.py"]),
]

for sub, args in STEPS:
    print(f"[run_rene] {sub}/{' '.join(args)}", flush=True)
    r = subprocess.run([PY] + args, cwd=os.path.join(HERE, sub), stdout=subprocess.DEVNULL)
    if r.returncode:
        sys.exit(f"[run_rene] failed: {sub}/{args[0]} (exit {r.returncode})")
print("[run_rene] done")
