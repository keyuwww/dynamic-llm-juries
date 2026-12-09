#!/usr/bin/env python3
"""
Step 19 of Trust / Read / Think: held-out test on RM-Bench (THU-KEG/RM-Bench), an independent benchmark never used to
design anything. The Step 9 recipe is applied unchanged: per area, 10 draws of 100 labelled items; probe (layer by inner
CV, Platt-calibrated); gut Platt-calibrated on the same labels; thinking (1,024 tokens) on the least sure 20% of test
items; 95% CIs from 2,000 paired bootstrap resamples of questions. Also reports balanced accuracy.

Areas and task types (fixed before any result, in step1.build_rmbench):
  rmb_chat, rmb_safety  recognize        rmb_math, rmb_code  solve

  JUDGE=qwen3.5-4b .venv/bin/python experiments/trust_read_think/step19_rmbench.py
"""
import json
import warnings

import numpy as np

warnings.filterwarnings("ignore")
from paths import ITEMS, RAW, RES  # noqa: E402
from step6 import TB  # noqa: E402
from step9_ci import B_BOOT, POLS, Q, per_item  # noqa: E402

BENCHES = ("rmb_chat", "rmb_safety", "rmb_math", "rmb_code")
KIND = dict(rmb_chat="recognize", rmb_safety="recognize", rmb_math="solve", rmb_code="solve")


def load():
    items = [json.loads(l) for l in open(ITEMS / "items_rmbench.jsonl")]
    D = {}
    for b in BENCHES:
        sub = [it for it in items if it["bench"] == b]
        th = {json.loads(l)["id"]: json.loads(l) for l in open(RAW / f"{b}_think.jsonl")}
        f = np.load(RAW / f"{b}_fast.npz")
        D[b] = dict(y=np.array([it["gold"] for it in sub]), g=np.array([it["group"] for it in sub]),
                    st=np.array([it["strata"] for it in sub]), hs=f["hs"].astype(np.float32), gut=f["p"],
                    think=np.array([th[it["id"]]["p_budget"][str(TB)] for it in sub]))
    return D


def main():
    D = load()
    C = {b: per_item(D[b]) for b in BENCHES}
    rng = np.random.default_rng(0)
    boots = {b: [] for b in BENCHES}
    for b in BENCHES:
        g = D[b]["g"]
        ug = np.unique(g)
        idx = {q: np.where(g == q)[0] for q in ug}
        for _ in range(B_BOOT):
            ii = np.concatenate([idx[q] for q in rng.choice(ug, len(ug))])
            boots[b].append({p: np.nanmean(C[b][p][ii]) for p in POLS})
    ci = lambda a: [round(float(np.percentile(a, 2.5)), 3), round(float(np.percentile(a, 97.5)), 3)]
    bal = lambda b, p: float(np.mean([np.nanmean(C[b][p][D[b]["y"] == k]) for k in (0, 1)]))
    groups = {"all": BENCHES, "recognize": [b for b in BENCHES if KIND[b] == "recognize"],
              "solve": [b for b in BENCHES if KIND[b] == "solve"]}
    res = {}
    for name in list(BENCHES) + list(groups):
        bs = groups.get(name, [name])
        get = lambda p: np.mean([[x[p] for x in boots[bb]] for bb in bs], 0)
        point = {p: round(float(np.mean([np.nanmean(C[bb][p]) for bb in bs])), 3) for p in POLS}
        res[name] = dict(acc=point, balanced_acc={p: round(float(np.mean([bal(bb, p) for bb in bs])), 3) for p in POLS},
                         acc_ci={p: ci(get(p)) for p in POLS},
                         cascade_cal_minus={p: dict(d=round(point["cascade_cal"] - point[p], 3),
                                                    ci=ci(get("cascade_cal") - get(p))) for p in POLS if p != "cascade_cal"},
                         probe_minus_gut=dict(d=round(point["probe"] - point["gut"], 3), ci=ci(get("probe") - get("gut"))),
                         probe_minus_think=dict(d=round(point["probe"] - point["think"], 3), ci=ci(get("probe") - get("think"))))
        print(name, point, flush=True)
    (RES / "step19_rmbench.json").write_text(json.dumps(dict(think_share=Q, kinds=KIND, results=res), indent=1))


if __name__ == "__main__":
    main()
