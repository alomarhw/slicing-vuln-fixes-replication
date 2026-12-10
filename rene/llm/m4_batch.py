"""LLM_PLAN.md step 4: submit requests through the Batch API, wait, and save every raw result with its usage.
The API key is read from the environment by the SDK and is never printed.
Usage: python3 m4_batch.py pilot      (20 items, seed 20261204, 4 views x 2 models = 160 requests)
       python3 m4_batch.py rest       (all items not in the pilot; run only after the PI's go-ahead)
       python3 m4_batch.py wait <batch_id>"""
import os, sys, json, random, time
import anthropic
from m3_requests import params, MODELS, VIEWS, OUT

SEED, PILOT_N = 20261204, 20
# batch prices per million tokens (50% of list): input, output
PRICE = {"sonnet": (1.0, 5.0), "haiku": (0.05, 0.25)}


def pilot_ids(n_items):
    return sorted(random.Random(SEED).sample(range(n_items), PILOT_N))


def submit(ids, tag):
    items = json.load(open(os.path.join(OUT, "llm_items.json")))
    reqs = [{"custom_id": f"{m}-{v}-{i}", "params": params(items[i], v, m)} for m in MODELS for v in VIEWS for i in ids]
    b = anthropic.Anthropic().messages.batches.create(requests=reqs)
    log = os.path.join(OUT, "batches.json")
    rec = json.load(open(log)) if os.path.exists(log) else []
    rec.append({"tag": tag, "batch_id": b.id, "n_requests": len(reqs), "item_ids": ids,
                "created": time.strftime("%Y-%m-%dT%H:%M:%S")})
    json.dump(rec, open(log, "w"), indent=1)
    print("submitted", tag, b.id, len(reqs), "requests", flush=True)
    return b.id


def wait(bid):
    c = anthropic.Anthropic()
    while True:
        b = c.messages.batches.retrieve(bid)
        if b.processing_status == "ended":
            break
        print(time.strftime("%H:%M"), b.processing_status, b.request_counts, flush=True)
        time.sleep(60)
    rows = []
    for r in c.messages.batches.results(bid):
        row = {"custom_id": r.custom_id, "type": r.result.type}
        if r.result.type == "succeeded":
            msg = r.result.message
            row.update(model=msg.model, stop_reason=msg.stop_reason,
                       text=next((x.text for x in msg.content if x.type == "text"), ""),
                       input_tokens=msg.usage.input_tokens, output_tokens=msg.usage.output_tokens)
        elif r.result.type == "errored":
            row["error"] = str(r.result.error)
        rows.append(row)
    with open(os.path.join(OUT, f"results_{bid}.jsonl"), "w") as f:
        for row in rows:
            f.write(json.dumps(row) + "\n")
    summarize(rows)


def summarize(rows):
    for m in MODELS:
        rs = [r for r in rows if r["custom_id"].startswith(m + "-")]
        ok = [r for r in rs if r["type"] == "succeeded"]
        tin = sum(r["input_tokens"] for r in ok); tout = sum(r["output_tokens"] for r in ok)
        cost = tin / 1e6 * PRICE[m][0] + tout / 1e6 * PRICE[m][1]
        stops = {}
        for r in ok:
            stops[r["stop_reason"]] = stops.get(r["stop_reason"], 0) + 1
        print(m, "requests", len(rs), "succeeded", len(ok), "stop reasons", stops,
              "mean output tokens", round(tout / max(1, len(ok))), "cost $%.2f" % cost, flush=True)


if __name__ == "__main__":
    if sys.argv[1] == "pilot":
        n = len(json.load(open(os.path.join(OUT, "llm_items.json"))))
        wait(submit(pilot_ids(n), "pilot"))
    elif sys.argv[1] == "rest":
        n = len(json.load(open(os.path.join(OUT, "llm_items.json"))))
        p = set(pilot_ids(n))
        wait(submit([i for i in range(n) if i not in p], "rest"))
    elif sys.argv[1] == "wait":
        wait(sys.argv[2])
