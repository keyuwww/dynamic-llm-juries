#!/usr/bin/env python3
"""
Step 14 of Trust / Read / Think: a dynamic jury with one confidence cutoff.

Judges: Qwen3.5-4B, gpt-oss-20b, Nemotron Nano 9B. Per judge and item (same 100-label draws as before):
  free verdict   calibrated gut or probe, whichever is more confident (cascade v3); free = no thinking
  think verdict  thinking at 1,024 tokens
Cost unit: thinking calls per item (one judge thinking on one item = 1). A single judge thinking on 20% of items = 0.2;
three judges each thinking on 20% = 0.6. All items of all 5 benchmarks are ranked together (one cutoff).

Juries:
  free vote             confidence-weighted vote of the 3 free verdicts (sum of calibrated log-odds)      cost 0
  dynamic, all think    one cutoff on the jury's summed log-odds; on the least sure items all 3 judges think; majority
  dynamic, unsure think one cutoff on each judge's own confidence across all (judge, item) calls; only those calls
                        think; then majority of the 3 verdicts
  think majority        every judge thinks on every item                                                  cost 3
  agreement (Isaac)     every judge thinks; judges whose gut and thinking agree vote                      cost 3
Single judges (cascade with one cutoff): each judge alone at cost 0.2 and at 0.6 (the jury's cost).
Accuracy = mean of the 5 benchmark accuracies; 95% CIs from paired bootstrap over questions.

  .venv/bin/python experiments/trust_read_think/step14_jury_pooled.py
"""
import json
import warnings
from pathlib import Path

import numpy as np
from sklearn.linear_model import LogisticRegression
from sklearn.model_selection import GroupKFold

warnings.filterwarnings("ignore")
from step2 import probe
from step6 import draw_labels
from step10_jury import load, pick_layer, BENCHES

HERE = Path(__file__).resolve().parent
import os
BASE = os.environ.get("JURY_BASE", "gutread")       # free verdict per judge: "read" (probe) or "gutread" (cascade)
JUDGES = ("qwen3.5-4b", "gpt-oss-20b", "nvidia-nemotron-nano-9b-v2")
SHORT = {"qwen3.5-4b": "qwen", "gpt-oss-20b": "gptoss", "nvidia-nemotron-nano-9b-v2": "nemotron"}
N_LAB, DRAWS, B_BOOT = 100, 10, 2000
conf = lambda p: np.abs(2 * p - 1)
lg = lambda p: np.log(np.clip(p, 1e-6, 1 - 1e-6) / (1 - np.clip(p, 1e-6, 1 - 1e-6)))


def judge_reads(J, y, g, lab, te):
    hs, gut = J["hs"], J["gut"]
    L = pick_layer(hs[lab], y[lab], g[lab])
    oof = np.zeros(len(lab))
    for a, c in GroupKFold(5).split(lab, y[lab], g[lab]):
        oof[c] = probe().fit(hs[lab[a], L], y[lab[a]]).decision_function(hs[lab[c], L])
    platt = LogisticRegression(C=1e4).fit(oof[:, None], y[lab])
    pr = platt.predict_proba(probe().fit(hs[lab, L], y[lab]).decision_function(hs[te, L])[:, None])[:, 1]
    calg = LogisticRegression(C=1e4).fit(lg(gut[lab])[:, None], y[lab])
    gc = calg.predict_proba(lg(gut[te])[:, None])[:, 1]
    free = pr if BASE == "read" else np.where(conf(gc) >= conf(pr), gc, pr)
    # labelled-item accuracy of the free verdict (cross-fitted probe), used to pick a "best" judge without test labels
    pl = platt.predict_proba(oof[:, None])[:, 1]
    gl = calg.predict_proba(lg(gut[lab])[:, None])[:, 1]
    lab_acc = float((((pl if BASE == "read" else np.where(conf(gl) >= conf(pl), gl, pl)) > 0.5) == y[lab]).mean())
    return free, J["think"][te], gut[te], lab_acc


def main():
    D = load(list(JUDGES))
    names = None
    C = {b: {} for b in BENCHES}
    cnt = {b: np.zeros(len(D[b]["y"])) for b in BENCHES}
    for seed in range(DRAWS):
        F, T, G, Y, BN, IX, PICK = [], [], [], [], [], [], []
        for b in BENCHES:
            d = D[b]
            lab = draw_labels(d["g"], np.random.default_rng(seed), N_LAB)
            te = np.setdiff1d(np.arange(len(d["y"])), lab)
            fr, th, gu, la = zip(*(judge_reads(d["J"][j], d["y"], d["g"], lab, te) for j in JUDGES))
            F.append(np.array(fr)); T.append(np.array(th)); G.append(np.array(gu))
            PICK += [int(np.argmax(la))] * len(te)
            Y.append(d["y"][te]); BN += [b] * len(te); IX.append(te)
            cnt[b][te] += 1
        F, T, G, Y, IX = (np.concatenate(F, 1), np.concatenate(T, 1), np.concatenate(G, 1), np.concatenate(Y),
                          np.concatenate(IX))
        PICK = np.array(PICK)
        BN = np.array(BN)
        n, nj = len(Y), len(JUDGES)
        v = lambda P: (P > 0.5).astype(int)
        maj = lambda V: (V.sum(0) * 2 > V.shape[0]).astype(int)
        jury_lo = lg(F).sum(0)
        out = {"free vote (weighted)": (jury_lo > 0).astype(int), "free vote (majority)": maj(v(F))}
        # dynamic, all think: jury budget in thinking calls per item -> share of items = cost / 3
        for cost in (0.3, 0.6):
            k = int(round(cost / nj * n))
            o = np.argsort(np.abs(jury_lo), kind="stable")[:k]
            V = v(F).copy()
            V[:, o] = v(T)[:, o]
            out[f"dynamic, all think @{cost}"] = maj(V)
            # dynamic, unsure think: the least confident (judge, item) calls across everything
            kc = int(round(cost * n))
            flat = np.argsort(conf(F).ravel(), kind="stable")[:kc]
            V = v(F).copy().ravel()
            V[flat] = v(T).ravel()[flat]
            out[f"dynamic, unsure think @{cost}"] = maj(V.reshape(nj, n))
        out["think majority @3"] = maj(v(T))
        out["gut majority @0"] = maj(v(G))
        # gut -> think jury: each judge thinks on its own least confident raw-gut calls (one cutoff), majority
        for cost in (0.6,):
            kc = int(round(cost * n))
            flat = np.argsort(conf(G).ravel(), kind="stable")[:kc]
            V = v(G).copy().ravel()
            V[flat] = v(T).ravel()[flat]
            out[f"gut->think jury @{cost}"] = maj(V.reshape(nj, n))
        # agreement jury (Isaac): judges whose gut and thinking agree vote with the thinking verdict
        agree = v(G) == v(T)
        out["agreement jury @3"] = np.where(agree.any(0), (np.where(agree, v(T), 0).sum(0) * 2 > agree.sum(0)).astype(int),
                                            maj(v(T)))
        # best judge picked per benchmark from the labelled items, cascade with one cutoff
        sel_f, sel_t = F[PICK, np.arange(n)], T[PICK, np.arange(n)]
        for cost in (0.2, 0.6):
            s = sel_f.copy()
            o = np.argsort(conf(sel_f), kind="stable")[:int(round(cost * n))]
            s[o] = sel_t[o]
            out[f"label-picked judge @{cost}"] = v(s)
        # single judges, cascade with one cutoff
        for i, j in enumerate(JUDGES):
            for cost in (0.2, 0.6):
                k = int(round(cost * n))
                o = np.argsort(conf(F[i]), kind="stable")[:k]
                s = F[i].copy()
                s[o] = T[i][o]
                out[f"{SHORT[j]} alone @{cost}"] = v(s)
            out[f"{SHORT[j]} think all @1"] = v(T[i])
        if names is None:
            names = list(out)
            for b in BENCHES:
                C[b] = {p: np.zeros(len(D[b]["y"])) for p in names}
        for p, pred in out.items():
            corr = (pred == Y).astype(float)
            for b in BENCHES:
                m = BN == b
                C[b][p][IX[m]] += corr[m]
    A = {b: {p: C[b][p] / np.where(cnt[b] == 0, np.nan, cnt[b]) for p in names} for b in BENCHES}
    rng = np.random.default_rng(0)
    boots = {}
    for b in BENCHES:
        g = D[b]["g"]
        ug = np.unique(g)
        ix = {q: np.where(g == q)[0] for q in ug}
        boots[b] = [{p: np.nanmean(A[b][p][ii]) for p in names}
                    for ii in (np.concatenate([ix[q] for q in rng.choice(ug, len(ug))]) for _ in range(B_BOOT))]
    ci = lambda x: [round(float(np.percentile(x, 2.5)), 3), round(float(np.percentile(x, 97.5)), 3)]
    get_all = lambda p: np.mean([[x[p] for x in boots[bb]] for bb in BENCHES], 0)
    res = dict(judges=JUDGES, benches={})
    for b in list(BENCHES) + ["all"]:
        acc = ({p: round(float(np.mean([np.nanmean(A[bb][p]) for bb in BENCHES])), 3) for p in names} if b == "all"
               else {p: round(float(np.nanmean(A[b][p])), 3) for p in names})
        res["benches"][b] = dict(acc=acc)
        print(f"== {b}: " + "  ".join(f"{p} {a}" for p, a in acc.items()), flush=True)
    key = "dynamic, unsure think @0.6"
    comp = {}
    for ref in names:
        if ref != key:
            comp[ref] = dict(d=round(res["benches"]["all"]["acc"][key] - res["benches"]["all"]["acc"][ref], 3),
                             ci=ci(get_all(key) - get_all(ref)))
    res["unsure_think_0.6_minus"] = comp
    key2 = "dynamic, all think @0.6"
    res["all_think_0.6_minus"] = {ref: dict(d=round(res["benches"]["all"]["acc"][key2] - res["benches"]["all"]["acc"][ref], 3),
                                            ci=ci(get_all(key2) - get_all(ref))) for ref in names if ref != key2}
    print("unsure-think @0.6 minus:", json.dumps(comp))
    out = HERE / "results" / "jury"
    out.mkdir(exist_ok=True)
    res["base"] = BASE
    (out / ("step14_jury_pooled.json" if BASE == "gutread" else f"step14_jury_pooled_{BASE}.json")).write_text(
        json.dumps(res, indent=1))


if __name__ == "__main__":
    main()
