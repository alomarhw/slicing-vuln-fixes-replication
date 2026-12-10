"""LINEVUL_PLAN.md step 2: LineVul line scores from the published checkpoint, with our own inference code.
No LineVul code is run; the checkpoint is loaded with weights_only=True.
Follows linevul_main.py: input <s> + first 510 tokens + </s>, padded to 512, mask = ids != pad; token score =
layer-0 attention received, summed over all query rows and the 12 heads; <s> and </s> zeroed; line score = sum of
the token scores on the line (tokens mapped to lines by character offsets).
Run with the 8839E .venv_codebert python. Usage: python l2_score.py [check|score]"""
import os, sys, json
import numpy as np
import torch
from torch import nn
from transformers import RobertaConfig, RobertaModel, RobertaTokenizerFast

HERE = os.path.dirname(os.path.abspath(__file__)); OUT = os.path.join(HERE, "out")
CKPT = os.path.join(HERE, "../../linevul_dl/ckpt/12heads_linevul_model.bin")
WS = os.path.abspath(os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", ".."))
torch.set_grad_enabled(False)


class LineVul(nn.Module):
    def __init__(self, cfg):
        super().__init__()
        self.roberta = RobertaModel(cfg, add_pooling_layer=False)
        self.dense = nn.Linear(cfg.hidden_size, cfg.hidden_size)
        self.out_proj = nn.Linear(cfg.hidden_size, 2)

    def forward(self, ids):
        o = self.roberta(ids, attention_mask=ids.ne(1), output_attentions=True)
        x = torch.tanh(self.dense(o.last_hidden_state[:, 0, :]))
        return torch.softmax(self.out_proj(x), -1), o.attentions


def load():
    cfg = RobertaConfig.from_pretrained("microsoft/codebert-base", num_labels=1, attn_implementation="eager")
    tok = RobertaTokenizerFast.from_pretrained("microsoft/codebert-base")
    sd = torch.load(CKPT, map_location="cpu", weights_only=True)
    m = LineVul(cfg).eval()
    mine = {k[len("encoder."):]: v for k, v in sd.items() if k.startswith("encoder.roberta.")}
    mine.update({"dense." + k.split(".")[-1]: v for k, v in sd.items() if k.startswith("classifier.dense.")})
    mine.update({"out_proj." + k.split(".")[-1]: v for k, v in sd.items() if k.startswith("classifier.out_proj.")})
    missing, unexpected = m.load_state_dict(mine, strict=False)
    missing = [k for k in missing if "position_ids" not in k]; unexpected = [k for k in unexpected if "position_ids" not in k]
    assert not missing and not unexpected, (missing, unexpected)
    return m, tok


def run(m, tok, code):
    enc = tok(code, add_special_tokens=False, return_offsets_mapping=True)
    ids, offs = enc["input_ids"][:510], enc["offset_mapping"][:510]
    full = [tok.cls_token_id] + ids + [tok.sep_token_id]
    full += [tok.pad_token_id] * (512 - len(full))
    prob, att = m(torch.tensor([full]))
    a = att[0][0].sum(dim=1).sum(dim=0).numpy()          # layer 0: sum over query rows, then over heads
    tokscore = a[1:1 + len(ids)]                            # drops <s>, </s> and padding
    starts = np.cumsum([0] + [len(l) + 1 for l in code.split("\n")])
    n = len(code.splitlines())
    line = np.zeros(n); covered = np.zeros(n, bool)
    for (s, _e), sc in zip(offs, tokscore):
        li = min(int(np.searchsorted(starts, s, side="right") - 1), n - 1)
        line[li] += sc; covered[li] = True
    return float(prob[0, 1]), line, covered, len(enc["input_ids"]) > 510


def main():
    mode = sys.argv[1] if len(sys.argv) > 1 else "score"
    m, tok = load()
    if mode == "check":   # implementation check on BigVul (may be LineVul training data: checks the code only)
        from sklearn.metrics import roc_auc_score
        rows = [json.loads(l) for l in open(os.path.join(WS, "data/bigvul_full/test.jsonl"))]
        rng = np.random.default_rng(20261202)
        vul = [r for r in rows if str(r.get("vul")) in ("1", "True")]; non = [r for r in rows if str(r.get("vul")) in ("0", "False")]
        pick = [vul[i] for i in rng.choice(len(vul), 150, replace=False)] + [non[i] for i in rng.choice(len(non), 150, replace=False)]
        y = [1] * 150 + [0] * 150
        p = [run(m, tok, r["func_before"])[0] for r in pick]
        auc = roc_auc_score(y, p)
        json.dump({"n": 300, "roc_auc": auc, "pred_pos_rate_vul": float(np.mean(np.array(p[:150]) > .5)),
                   "pred_pos_rate_non": float(np.mean(np.array(p[150:]) > .5))}, open(os.path.join(OUT, "linevul_check.json"), "w"), indent=1)
        print("ROC-AUC", round(auc, 3), "| flagged vul", np.mean(np.array(p[:150]) > .5), "non", np.mean(np.array(p[150:]) > .5))
        return
    recs = json.load(open(os.path.join(OUT, "recent_pairs.json")))
    res = []
    for i, r in enumerate(recs):
        prob, line, covered, trunc = run(m, tok, r["func_before"])
        n = r["n"]
        scored = [li for li in sorted(range(n), key=lambda li: (-line[li], li)) if covered[li]]
        order = scored + [li for li in range(n) if not covered[li]]
        res.append({"prob": prob, "truncated": trunc, "n_scored_lines": len(scored),
                    "dels_beyond_window": sum(1 for d in r["dels"] if not covered[d]), "order_linevul": order})
        if (i + 1) % 50 == 0:
            print(i + 1, flush=True)
    json.dump(res, open(os.path.join(OUT, "linevul_scores.json"), "w"))
    print("done", len(res))


if __name__ == "__main__":
    main()
