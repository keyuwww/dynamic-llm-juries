#!/usr/bin/env python3
"""
Step 18 of Trust / Read / Think: route believed items to thinking or to an expert reference (BFF, Qwen3.5-4B).

Base policy: Read -> Think with one pooled 20% cutoff over all 5 benchmarks (as Steps 13 / 17). On top of it, an extra
budget of s% of BFF items gets one more action:
  action    think   the 1,024-token thinking verdict (already saved)
            ref     the judge's verdict with a reference answer in the prompt (thinking off; Keyu's runs, branch
                    keyu/mech-interp): REF=bffref the expert answer, REF=bffkimi Kimi-K3.1-Pro's own answer
  chosen by random            items in random order
            least sure        lowest calibrated probe confidence first (our usual signal)
            one solve         items where the judge's one own solve matches the candidate first (believed), least sure
                              first within each group  [cheap: one short generation]
            7 solves (oracle) highest belief first (Keyu's 7 solves; too costly to use in practice, an upper bound)
For "think", the extra items are chosen among items not already thinking. For "ref", among all items (a reference
can also overrule a thinking verdict). Accuracy on BFF test items that have a belief score and a reference verdict,
averaged over 10 label draws; 95% CIs by paired bootstrap over questions.

  JUDGE=qwen3.5-4b .venv/bin/python experiments/trust_read_think/step18_route.py
"""
import json
import os
import re

import numpy as np

from paths import JUDGE, RES  # noqa: E402
from step17_belief import BENCHES, DRAWS, Q, conf, git_bytes, join, load, reads  # noqa: E402

SHARES = [round(x, 2) for x in np.arange(0, 1.0001, 0.05)]
B_BOOT = 2000
REF = os.environ.get("REF", "bffref")      # bffref = expert reference; bffkimi = Kimi-K3.1-Pro's own answer


def ref_verdicts(kid):
    ref = {}
    for l in git_bytes(f"out/gen_{REF}.jsonl").decode().splitlines():
        r = json.loads(l)
        if r["model"] != JUDGE:
            continue
        m = re.findall(r"VERDICT:\s*\**\s*(CORRECT|INCORRECT)", r["text"])
        if m:
            ref[r["cache_key"].split("|", 2)[2]] = int(m[-1] == "CORRECT")
    return np.array([ref.get(k, np.nan) if k else np.nan for k in kid], float)


def main():
    J = join()
    D = load()
    d, j = D["bff"], J["bff"]
    y, g = d["y"], d["g"]
    ref = ref_verdicts(j["kid"])
    keep = ~np.isnan(ref) & ~np.isnan(j["belief"]) & ~np.isnan(j["match0"])
    print(f"BFF items with reference + belief + one-solve: {keep.sum()} of {len(y)}", flush=True)
    th = (d["think"] > .5).astype(int)
    rng0 = np.random.default_rng(123)
    orders = ("random", "least sure", "one solve", "7 solves (oracle)")
    curves = {(a, o): np.zeros((len(SHARES), len(y))) for a in ("think", "ref") for o in orders}
    fixed = {k: np.zeros(len(y)) for k in ("base", "read", "think all", "ref all", "1s->think", "1s->ref",
                                           "1s->ref, sure only", "least sure->ref @1s share")}
    share1s, cnt = [], np.zeros(len(y))
    for seed in range(DRAWS):
        R = {b: reads(D[b], seed) for b in BENCHES}
        pr_all = np.concatenate([R[b][2] for b in BENCHES])
        bench = np.concatenate([[b] * len(R[b][1]) for b in BENCHES])
        tt = np.concatenate([D[b]["think"][R[b][1]] for b in BENCHES])
        routed_all = np.zeros(len(pr_all), bool)
        routed_all[np.argsort(conf(pr_all), kind="stable")[:int(round(Q * len(pr_all)))]] = True
        te = R["bff"][1]
        te = te[keep[te]]
        m = bench == "bff"
        pos = {i: k for k, i in enumerate(R["bff"][1])}
        sel = np.array([pos[i] for i in te])
        pr, routed = pr_all[m][sel], routed_all[m][sel]
        base = np.where(routed, tt[m][sel] > .5, pr > .5).astype(int)
        c = conf(pr)
        m0, bel = j["match0"][te], j["belief"][te]
        n = len(te)
        rnd = rng0.permutation(n)
        rank = {"random": np.argsort(rnd, kind="stable"),
                "least sure": np.argsort(c, kind="stable"),
                "one solve": np.lexsort((c, -m0)),
                "7 solves (oracle)": np.lexsort((c, -bel))}
        for a in ("think", "ref"):
            act = th[te] if a == "think" else ref[te].astype(int)
            for o in orders:
                order = rank[o] if a == "ref" else rank[o][~routed[rank[o]]]
                for si, s in enumerate(SHARES):
                    v = base.copy()
                    pick = order[:int(round(s * n))]
                    v[pick] = act[pick]
                    curves[(a, o)][si, te] += v == y[te]
        # named policies
        flag = m0 == 1
        share1s.append(flag.mean())
        out = {"base": base, "read": (pr > .5).astype(int), "think all": th[te], "ref all": ref[te].astype(int)}
        v = base.copy(); v[flag & ~routed] = th[te][flag & ~routed]; out["1s->think"] = v
        v = base.copy(); v[flag] = ref[te][flag]; out["1s->ref"] = v
        v = base.copy(); v[flag & ~routed] = ref[te][flag & ~routed]; out["1s->ref, sure only"] = v
        v = base.copy(); k = np.argsort(c, kind="stable")[:flag.sum()]; v[k] = ref[te][k]
        out["least sure->ref @1s share"] = v
        for kk, vv in out.items():
            fixed[kk][te] += vv == y[te]
        cnt[te] += 1
    ok = cnt > 0
    A = {k: v[ok] / cnt[ok] for k, v in fixed.items()}
    C = {k: v[:, ok] / cnt[ok] for k, v in curves.items()}
    gq = g[ok]
    ug = np.unique(gq)
    ix = {q: np.where(gq == q)[0] for q in ug}
    rng = np.random.default_rng(0)
    boots = [np.concatenate([ix[q] for q in rng.choice(ug, len(ug))]) for _ in range(B_BOOT)]
    ci = lambda a, b: [round(float(np.percentile([a[i].mean() - b[i].mean() for i in boots], q)), 3) for q in (2.5, 97.5)]
    f1 = keep & (j["match0"] == 1)
    flagged = dict(n=int(f1.sum()), right_share=round(float(y[f1].mean()), 3), wrong_caught=int((f1 & (y == 0)).sum()),
                   wrong_total=int((keep & (y == 0)).sum()))
    res = dict(judge=JUDGE, n_items=int(ok.sum()), believed_flagged=flagged, one_solve_share=round(float(np.mean(share1s)), 3),
               shares=SHARES,
               curves={f"{a} | {o}": [round(float(x), 4) for x in C[(a, o)].mean(1)] for (a, o) in curves},
               policies={k: round(float(v.mean()), 4) for k, v in A.items()},
               vs_base={k: dict(d=round(float(A[k].mean() - A["base"].mean()), 4), ci=ci(A[k], A["base"]))
                        for k in A if k != "base"},
               ref_1s_vs_least_sure=dict(d=round(float(A["1s->ref"].mean() - A["least sure->ref @1s share"].mean()), 4),
                                         ci=ci(A["1s->ref"], A["least sure->ref @1s share"])))
    # same-budget comparison at 10/20/30% extra
    res["at_share"] = {}
    for s in (0.1, 0.2, 0.3, 0.5):
        si = SHARES.index(s)
        res["at_share"][str(s)] = {f"{a} | {o}": round(float(C[(a, o)][si].mean()), 4) for (a, o) in curves}
        res["at_share"][str(s)]["one solve vs least sure (ref)"] = dict(
            d=round(float(C[("ref", "one solve")][si].mean() - C[("ref", "least sure")][si].mean()), 4),
            ci=ci(C[("ref", "one solve")][si], C[("ref", "least sure")][si]))
        res["at_share"][str(s)]["least sure: ref vs think"] = dict(
            d=round(float(C[("ref", "least sure")][si].mean() - C[("think", "least sure")][si].mean()), 4),
            ci=ci(C[("ref", "least sure")][si], C[("think", "least sure")][si]))
        res["at_share"][str(s)]["least sure ref vs base"] = dict(
            d=round(float(C[("ref", "least sure")][si].mean() - A["base"].mean()), 4),
            ci=ci(C[("ref", "least sure")][si], A["base"]))
        res["at_share"][str(s)]["one solve vs least sure (think)"] = dict(
            d=round(float(C[("think", "one solve")][si].mean() - C[("think", "least sure")][si].mean()), 4),
            ci=ci(C[("think", "one solve")][si], C[("think", "least sure")][si]))
    print(json.dumps({k: res[k] for k in ("n_items", "one_solve_share", "policies", "vs_base", "ref_1s_vs_least_sure",
                                          "at_share")}, indent=1))
    res["ref"] = REF
    (RES / ("step18_route.json" if REF == "bffref" else f"step18_route_{REF}.json")).write_text(json.dumps(res, indent=1))


if __name__ == "__main__":
    main()
