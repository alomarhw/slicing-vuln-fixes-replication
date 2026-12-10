"""Section VI: slice_audit's speed and slice size on tcpdump 4.99.7, two runs.
Download and unpack https://www.tcpdump.org/release/tcpdump-4.99.7.tar.xz (sha256 below); the source is only parsed.
Usage: python3 audit_tcpdump.py TCPDUMP_DIR [--out tcpdump_4.99.7_summary.json]
Timings depend on the machine; files, functions, lines and slice_share do not."""
import argparse, datetime, json, os, platform, subprocess, sys, tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.abspath(os.path.join(HERE, "..", ".."))
SHA256 = "39675dfa06fb0e99be8da5d4a1784acbaab58ae0870231d956ff7870cb99eec1"

ap = argparse.ArgumentParser()
ap.add_argument("src"); ap.add_argument("--out", default=os.path.join(HERE, "tcpdump_4.99.7_summary.json"))
ap.add_argument("--runs", type=int, default=2)
a = ap.parse_args()
runs = []
with tempfile.TemporaryDirectory() as tmp:
    for _ in range(a.runs):
        r = subprocess.run([sys.executable, os.path.join(ROOT, "slice_audit.py"), a.src, "--out", os.path.join(tmp, "r.jsonl")],
                           capture_output=True, text=True, check=True)
        line = [l for l in r.stderr.splitlines() if l.startswith('{"summary"')][-1]
        runs.append(json.loads(line)["summary"])
res = {"measured": datetime.date.today().isoformat(),
       "source": "https://www.tcpdump.org/release/tcpdump-4.99.7.tar.xz", "sha256": SHA256,
       "command": "python3 slice_audit.py tcpdump-4.99.7 --out report.jsonl (source only parsed, never built or run)",
       "machine": platform.processor() or platform.machine(), "runs": runs}
json.dump(res, open(a.out, "w"), indent=1)
print(json.dumps(res, indent=1))
