#!/usr/bin/env python3
"""
Step 17 of Trust / Read / Think: does the policy have a belief blind spot? (joins Keyu's belief data, branch
keyu/mech-interp, experiments/anchoring_early_answer)

Belief (Keyu): the judge answers the question alone 7 times (T = 0.7); belief = share of those answers that reach the
candidate's final answer (0/7 .. 7/7). match0 = whether one extra solve (sample 0) reached it (the "one solve" check).
Keyu's clean labels drop RB2-Math "wrong" answers that reach the right value; we drop the same items.

  Step 0  join: our Math / BFF items <-> Keyu's items by candidate text (Qwen3.5-4B only: Keyu has no belief for our
          other judges)
  Step 1  blind spot: by belief level, how often wrong answers are approved by gut, read, think-on-all and
          read -> think (one pooled 20% cutoff over all 5 benchmarks, as Step 13), how many are sent to think, and how
          often thinking then fixes them. 10 label draws, test items only.
  Step 2  free belief read: a probe on the same verdict-position hidden state predicts high belief (>= 4/7) from the
          same 100 labelled items; compared with the one-solve check and with the judge's own confidence.

  JUDGE=qwen3.5-4b .venv/bin/python experiments/trust_read_think/step17_belief.py
"""
import gzip
import io
import json
import re
import subprocess
import warnings

import numpy as np
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import roc_auc_score
from sklearn.model_selection import GroupKFold

warnings.filterwarnings("ignore")
from paths import HERE, ITEMS, JUDGE, RES  # noqa: E402
from step2 import probe  # noqa: E402
from step5 import pick_layer  # noqa: E402
from step6 import draw_labels, load  # noqa: E402

BENCHES = ("safety", "focus", "math", "bff", "factuality")
KB = {"math": "rb2math", "bff": "bff"}
BRANCH, KDIR = "origin/keyu/mech-interp", "experiments/anchoring_early_answer"
N_LAB, DRAWS, Q, B_BOOT = 100, 10, 0.2, 2000
BINS = (("0/7", 0, 0), ("1-3", 1, 3), ("4-6", 4, 6), ("7/7", 7, 7))
conf = lambda p: np.abs(2 * p - 1)
lg = lambda p: np.log(np.clip(p, 1e-6, 1 - 1e-6) / (1 - np.clip(p, 1e-6, 1 - 1e-6)))
norm = lambda s: re.sub(r"\s+", " ", s).strip()


def git_bytes(path):
    return subprocess.run(["git", "show", f"{BRANCH}:{KDIR}/{path}"], capture_output=True, check=True,
                          cwd=HERE).stdout


# ------------------------------------------------------------------------------------------------ Step 0: join
def join():
    jobs = [json.loads(l) for l in gzip.open(io.BytesIO(git_bytes(
        "c3_job/experiments/anchoring_early_answer/inputs/readout_jobs.jsonl.gz")))]
    rows = {r["item"]: r for r in json.loads(git_bytes("out/belief_rows_clean.json")) if r["judge"] == JUDGE}
    items = [json.loads(l) for f in ("items.jsonl", "items_factuality.jsonl") for l in open(ITEMS / f)]
    J = {}
    for b, kb in KB.items():
        cand = [(norm(c), r["item_id"]) for r in jobs if r["bench"] == kb and r["judge"] == JUDGE
                for c in r["candidates"]]
        sub = [it for it in items if it["bench"] == b]
        kid, bel, m0, kg = [], [], [], []
        for it in sub:
            t = norm(it["text"])
            # the candidate being judged is the last answer in the prompt (turn-2 prompts also contain turn 1)
            hit = sorted((t.rfind(c[:400]), len(c), i) for c, i in cand if c[:400] in t)
            k = hit[-1][2] if hit else None
            r = rows.get(k)
            kid.append(k)
            bel.append(np.nan if r is None or r["belief"] is None else round(r["belief"] * 7))
            m0.append(np.nan if r is None or r.get("match0") is None else r["match0"])
            kg.append(np.nan if r is None else r["target_ok"])
        J[b] = dict(kid=kid, belief=np.array(bel, float), match0=np.array(m0, float), kgold=np.array(kg, float))
        y = np.array([it["gold"] for it in sub])
        ok = ~np.isnan(J[b]["belief"])
        print(f"[join] {b}: {len(sub)} items, matched {sum(k is not None for k in kid)}, with belief {ok.sum()}, "
              f"label agrees {int((J[b]['kgold'][ok] == y[ok]).sum())}/{ok.sum()}", flush=True)
    return J


# ------------------------------------------------------------------------------------- per-draw reads (Step 13)
def reads(d, seed):
    y, g, hs, gut = d["y"], d["g"], d["hs"], d["gut"]
    lab = draw_labels(g, np.random.default_rng(seed), N_LAB)
    te = np.setdiff1d(np.arange(len(y)), lab)
    L = pick_layer(hs[lab], y[lab], g[lab], 20)
    oof = np.zeros(len(lab))
    for a, c in GroupKFold(5).split(lab, y[lab], g[lab]):
        oof[c] = probe().fit(hs[lab[a], L], y[lab[a]]).decision_function(hs[lab[c], L])
    platt = LogisticRegression(C=1e4).fit(oof[:, None], y[lab])
    pr = platt.predict_proba(probe().fit(hs[lab, L], y[lab]).decision_function(hs[te, L])[:, None])[:, 1]
    gc = LogisticRegression(C=1e4).fit(lg(gut[lab])[:, None], y[lab]).predict_proba(lg(gut[te])[:, None])[:, 1]
    return lab, te, pr, gc


def belief_probe(d, hi, lab, te):
    """Probe for high belief, trained on the labelled items that have a belief score."""
    ok = lab[~np.isnan(hi[lab])]
    if len(np.unique(hi[ok])) < 2:
        return None
    L = pick_layer(d["hs"][ok], hi[ok].astype(int), d["g"][ok], 20)
    return probe().fit(d["hs"][ok, L], hi[ok].astype(int)).decision_function(d["hs"][te, L])


def main():
    J = join()
    D = load()
    keys = ("gut", "read", "think", "policy", "routed", "conf", "bprobe")
    A = {b: {k: np.zeros(len(D[b]["y"])) for k in keys} for b in KB}
    cnt = {b: np.zeros(len(D[b]["y"])) for b in KB}
    auc = {b: {k: [] for k in ("belief probe", "one solve", "judge confidence (read)", "gut P(correct)")}
           for b in KB}
    auc_w = {b: {k: [] for k in auc[b]} for b in KB}
    for seed in range(DRAWS):
        R = {b: reads(D[b], seed) for b in BENCHES}
        bench = np.concatenate([[b] * len(R[b][1]) for b in BENCHES])
        pr = np.concatenate([R[b][2] for b in BENCHES])
        tt = np.concatenate([D[b]["think"][R[b][1]] for b in BENCHES])
        routed = np.zeros(len(pr), bool)
        routed[np.argsort(conf(pr), kind="stable")[:int(round(Q * len(pr)))]] = True
        pol = np.where(routed, tt, pr)
        for b in KB:
            m = bench == b
            lab, te, prb, gcb = R[b]
            d = D[b]
            A[b]["gut"][te] += gcb > .5
            A[b]["read"][te] += prb > .5
            A[b]["think"][te] += d["think"][te] > .5
            A[b]["policy"][te] += pol[m] > .5
            A[b]["routed"][te] += routed[m]
            A[b]["conf"][te] += conf(prb)
            cnt[b][te] += 1
            # Step 2: free belief read, trained on the same labelled items
            bel = J[b]["belief"]
            hi = np.where(np.isnan(bel), np.nan, (bel >= 4).astype(float))
            s = belief_probe(d, hi, lab, te)
            if s is None:
                continue
            A[b]["bprobe"][te] += s
            ok = ~np.isnan(hi[te])
            for wrong_only, store in ((False, auc), (True, auc_w)):
                mm = ok & ((d["y"][te] == 0) if wrong_only else True)
                yy = hi[te][mm]
                if len(np.unique(yy)) < 2:
                    continue
                store[b]["belief probe"].append(roc_auc_score(yy, s[mm]))
                m0 = J[b]["match0"][te][mm]
                k0 = ~np.isnan(m0)
                store[b]["one solve"].append(roc_auc_score(yy[k0], m0[k0]))
                store[b]["judge confidence (read)"].append(roc_auc_score(yy, prb[mm]))
                store[b]["gut P(correct)"].append(roc_auc_score(yy, d["gut"][te][mm]))
    res = dict(judge=JUDGE, join={}, blind_spot={}, belief_read={})
    rng = np.random.default_rng(0)
    for b in KB:
        n = np.where(cnt[b] == 0, np.nan, cnt[b])
        F = {k: A[b][k] / n for k in keys}
        y, bel, g = D[b]["y"], J[b]["belief"], D[b]["g"]
        res["join"][b] = dict(items=len(y), with_belief=int((~np.isnan(bel)).sum()),
                              wrong_with_belief=int(((~np.isnan(bel)) & (y == 0)).sum()))
        rows = {}
        for name, lo, hi_ in BINS:
            m = (y == 0) & (bel >= lo) & (bel <= hi_) & ~np.isnan(F["policy"])
            r = F["routed"][m]
            fix = (F["think"][m] < .5)
            rows[name] = dict(n=int(m.sum()),
                              approved_gut=round(float(np.mean(F["gut"][m])), 3) if m.any() else None,
                              approved_read=round(float(np.mean(F["read"][m])), 3) if m.any() else None,
                              approved_think_all=round(float(np.mean(F["think"][m])), 3) if m.any() else None,
                              approved_read_think=round(float(np.mean(F["policy"][m])), 3) if m.any() else None,
                              sent_to_think=round(float(np.mean(r)), 3) if m.any() else None,
                              think_fixes=round(float(np.mean(fix)), 3) if m.any() else None,
                              read_confidence=round(float(np.mean(F["conf"][m])), 3) if m.any() else None)
        # share of the policy's remaining errors (approved wrong answers) that are strongly believed
        w = (y == 0) & ~np.isnan(bel) & ~np.isnan(F["policy"])
        err = F["policy"][w]
        strong = bel[w] >= 4
        # bootstrap over questions: strong (>=4/7) minus none (0/7), for approval and routing
        ug = np.unique(g[w])
        ix = {q: np.where(g[w] == q)[0] for q in ug}
        diffs = {"approved_read_think": [], "sent_to_think": []}
        for _ in range(B_BOOT):
            ii = np.concatenate([ix[q] for q in rng.choice(ug, len(ug))])
            bb = bel[w][ii]
            for k, v in (("approved_read_think", F["policy"][w][ii]), ("sent_to_think", F["routed"][w][ii])):
                hi_m, lo_m = bb >= 4, bb == 0
                if hi_m.any() and lo_m.any():
                    diffs[k].append(v[hi_m].mean() - v[lo_m].mean())
        hi_m, lo_m = bel[w] >= 4, bel[w] == 0
        res["blind_spot"][b] = dict(
            by_belief=rows,
            strong_share_of_wrong=round(float(strong.mean()), 3),
            strong_share_of_errors=round(float(err[strong].sum() / max(err.sum(), 1e-9)), 3),
            strong_minus_none={k: dict(d=round(float(F[k2][w][hi_m].mean() - F[k2][w][lo_m].mean()), 3),
                                       ci=[round(float(np.percentile(v, 2.5)), 3),
                                           round(float(np.percentile(v, 97.5)), 3)])
                               for k, k2, v in (("approved_read_think", "policy", diffs["approved_read_think"]),
                                                ("sent_to_think", "routed", diffs["sent_to_think"]))})
        res["belief_read"][b] = dict(
            all_answers={k: round(float(np.mean(v)), 3) if v else None for k, v in auc[b].items()},
            wrong_answers={k: round(float(np.mean(v)), 3) if v else None for k, v in auc_w[b].items()},
            positives_all=int(np.nansum(bel >= 4)), positives_wrong=int(np.nansum((bel >= 4) & (y == 0))))
        print(f"== {b}", json.dumps(res["blind_spot"][b], indent=1), json.dumps(res["belief_read"][b]), flush=True)
    (RES / "step17_belief.json").write_text(json.dumps(res, indent=1))


if __name__ == "__main__":
    main()
