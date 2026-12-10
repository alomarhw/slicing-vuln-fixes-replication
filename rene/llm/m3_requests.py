"""LLM_PLAN.md step 3: render the four views and build the Messages requests. The `count` mode calls only the free
token-counting endpoint; it sends no generation request. The API key is read from the environment by the SDK and is
never printed. Usage: python3 m3_requests.py show <i> <view> | count"""
import os, sys, json
from concurrent.futures import ThreadPoolExecutor

HERE = os.path.dirname(os.path.abspath(__file__)); OUT = os.path.join(HERE, "out")
MODELS = {"sonnet": "claude-sonnet-5-5", "haiku": "claude-haiku-5-5"}
VIEWS = ("whole", "slice", "vm", "window")
SYSTEM = "You are a security auditor reviewing C code."
TASK = ("This C function contains a security vulnerability that a later commit fixed. Some lines may be omitted. "
        "List up to 10 line numbers, most likely first, that the fix most likely deletes or changes. "
        "Only use line numbers shown.")
SCHEMA = {"type": "object", "properties": {"lines": {"type": "array", "items": {"type": "integer"}}},
          "required": ["lines"], "additionalProperties": False}
MAX_TOKENS, EFFORT = 16000, "medium"


def shown(item, view):
    return set(range(item["n"])) if view == "whole" else set(item[view])


def render(item, view):
    """Original 1-based line numbers; each run of omitted lines becomes one '...' line."""
    lines, keep, out, gap = item["func_before"].splitlines(), shown(item, view), [], False
    for i, s in enumerate(lines):
        if i in keep:
            out.append(f"{i + 1:>4}  {s}"); gap = False
        elif not gap:
            out.append("   ..."); gap = True
    return "\n".join(out)


def params(item, view, model):
    return {"model": MODELS[model], "max_tokens": MAX_TOKENS, "system": SYSTEM,
            "thinking": {"type": "adaptive"},
            "output_config": {"effort": EFFORT, "format": {"type": "json_schema", "schema": SCHEMA}},
            "messages": [{"role": "user", "content": f"```c\n{render(item, view)}\n```\n\n{TASK}"}]}


def count():
    import anthropic
    client = anthropic.Anthropic()
    items = json.load(open(os.path.join(OUT, "llm_items.json")))
    jobs = [(i, v, m) for m in MODELS for i in range(len(items)) for v in VIEWS]

    def one(job):
        i, v, m = job
        p = params(items[i], v, m)
        r = client.messages.count_tokens(model=p["model"], system=p["system"], messages=p["messages"],
                                         thinking=p["thinking"], output_config=p["output_config"])
        return {"i": i, "view": v, "model": m, "input_tokens": r.input_tokens}

    with ThreadPoolExecutor(8) as ex:
        res = list(ex.map(one, jobs))
    json.dump(res, open(os.path.join(OUT, "token_counts.json"), "w"))
    for m in MODELS:
        for v in VIEWS:
            t = [r["input_tokens"] for r in res if r["model"] == m and r["view"] == v]
            print(m, v, "calls", len(t), "input tokens", sum(t), "mean", round(sum(t) / len(t)))


if __name__ == "__main__":
    if sys.argv[1] == "show":
        it = json.load(open(os.path.join(OUT, "llm_items.json")))[int(sys.argv[2])]
        print(params(it, sys.argv[3], "sonnet")["messages"][0]["content"])
        print("\n# deleted lines (1-based):", [d + 1 for d in it["dels"]])
    else:
        count()
