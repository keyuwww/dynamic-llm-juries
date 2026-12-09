#!/usr/bin/env python3
"""
Step 20b of Trust / Read / Think: the untrained-judge control. The same Qwen3.5-4B architecture with random weights
(step1 --random-init) reads the same prompts; its hidden state at the verdict position goes through the exact Step 20
probe pipeline (10 draws of ~100 labels, layer by inner CV, Platt). If the probe were only learning the task from the
text, it would work about as well here; if it reads what the trained judge knows, it should fall to near the text-only
controls. The untrained probe is also swapped into the Gut + Read -> Think policy (gut and thinking stay the trained
judge's).

  modal run experiments/trust_read_think/step1.py::main --which fast --benches safety,focus,factuality,math,bff --random-init
  JUDGE=qwen3.5-4b .venv/bin/python experiments/trust_read_think/step20_random.py
  SET=rmb JUDGE=qwen3.5-4b .venv/bin/python experiments/trust_read_think/step20_random.py   # RM-Bench (--items-file items_rmbench.jsonl)
"""
import json

import numpy as np
from joblib import Parallel, delayed

from paths import RAW, RES
from step6 import draw_labels
from step20_controls import BENCHES, DRAWS, KIND, N_LAB, SUFFIX, load, lr_fit, platt_fit, policy, probe_scores, score


def one_draw(d, hr, seed):
    y, g, hs, gut, think = d["y"], d["g"], d["hs"], d["gut"], d["think"]
    lab = draw_labels(g, np.random.default_rng(seed), N_LAB)
    te = np.setdiff1d(np.arange(len(y)), lab)
    yt = y[te]
    real, _ = probe_scores(hs, y, g, lab, te)
    rand, L = probe_scores(hr, y, g, lab, te)
    return dict(probe=dict(real=score(real, yt), untrained=score(rand, yt)), layer=int(L),
                policy=dict(real=score(policy(gut, think, real, y, lab, te), yt)["acc"],
                            untrained=score(policy(gut, think, rand, y, lab, te), yt)["acc"]),
                layers=[score(platt_fit(lr_fit(), lambda i, l=l: hr[i, l], y, g, lab, te), yt)["auc"]
                        for l in range(1, hr.shape[1])])


def main():
    D = load()
    res = {}
    for b in BENCHES:
        hr = np.load(RAW / f"rand_{b}_fast.npz")["hs"].astype(np.float32)
        rows = Parallel(n_jobs=-1)(delayed(one_draw)(D[b], hr, s) for s in range(DRAWS))
        m = lambda xs: round(float(np.mean(xs)), 3)
        res[b] = dict(probe={k: {s: m([r["probe"][k][s] for r in rows]) for s in ("acc", "auc")} for k in ("real", "untrained")},
                      policy={k: m([r["policy"][k] for r in rows]) for k in ("real", "untrained")},
                      layers=[m(x) for x in np.array([r["layers"] for r in rows]).T],
                      picked_layers=[r["layer"] for r in rows])
        p = res[b]["probe"]
        print(f"{b:11s} probe acc real {p['real']['acc']:.3f} untrained {p['untrained']['acc']:.3f} | auc real "
              f"{p['real']['auc']:.3f} untrained {p['untrained']['auc']:.3f} | policy real {res[b]['policy']['real']:.3f} "
              f"untrained {res[b]['policy']['untrained']:.3f}", flush=True)
    (RES / f"step20_random{SUFFIX}.json").write_text(json.dumps(dict(kinds=KIND, results=res), indent=1))


if __name__ == "__main__":
    main()
