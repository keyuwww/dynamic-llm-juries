"""Aggregates Step 21 (cost and label sweeps) into the four panels (task type x benchmark set), averaged over judges.

Accuracy and cost at each thinking share are averaged over every (judge, benchmark) in a panel. 95% bands: questions
are resampled within each benchmark (the same resample for every policy and judge), then averaged like the point value.
"""
import json

import numpy as np

from paths import HERE

JUDGES = ("qwen3.5-4b", "gpt-oss-20b", "nvidia-nemotron-nano-9b-v2")
SETS = {"orig": "", "rmb": "_rmbench"}
POLS = ("cascade_cal", "gut_think", "router_think", "probe_think", "random_think")
BUDGETS = (512, 1024, 2048, 4096)
B_BOOT = 1000


def load():
    R, A = {}, {}
    for s, tag in SETS.items():
        for j in JUDGES:
            R[s, j] = json.load(open(HERE / "results" / j / f"step21_cost{tag}.json"))["results"]
            A[s, j] = dict(np.load(HERE / "results" / j / f"step21_cost{tag}_items.npz", allow_pickle=True))
    return R, A


def panels(R):
    out = {}
    for s in SETS:
        kinds = R[s, JUDGES[0]]
        for k in ("recognize", "solve"):
            out[s, k] = [b for b in kinds if kinds[b]["kind"] == k]
    return out


def bands(R, A, s, benches, rng):
    """(B_BOOT, policy, q) accuracies averaged like the point estimate."""
    nq = len(R[s, JUDGES[0]][benches[0]]["qs"])
    tot = np.zeros((B_BOOT, len(POLS), nq))
    for b in benches:
        g = A[s, JUDGES[0]][f"{b}|group"]
        ug = np.unique(g)
        idx = {q: np.where(g == q)[0] for q in ug}
        for t in range(B_BOOT):
            ii = np.concatenate([idx[q] for q in rng.choice(ug, len(ug))])
            for pi, p in enumerate(POLS):
                tot[t, pi] += np.mean([np.nanmean(A[s, j][f"{b}|{p}"][:, ii], 1) for j in JUDGES], 0)
    return tot / len(benches)


def aggregate():
    R, A = load()
    P = panels(R)
    rng = np.random.default_rng(0)
    res = {}
    for (s, k), benches in P.items():
        rows = [R[s, j][b] for j in JUDGES for b in benches]
        mean = lambda f: np.mean([f(r) for r in rows], 0)
        pan = dict(benches=benches, qs=rows[0]["qs"],
                   acc={p: mean(lambda r: np.array(r["acc"][p])).tolist() for p in POLS},
                   cost={p: mean(lambda r: np.array(r["cost"][p])).tolist() for p in POLS},
                   fixed={f: dict(acc=float(mean(lambda r: r["fixed"][f]["acc"])),
                                  cost=float(mean(lambda r: r["fixed"][f]["cost"]))) for f in rows[0]["fixed"]})
        bt = bands(R, A, s, benches, rng)
        pan["band"] = {p: [np.percentile(bt[:, i], 2.5, 0).tolist(), np.percentile(bt[:, i], 97.5, 0).tolist()]
                       for i, p in enumerate(POLS)}
        d = bt[:, 0, 4] - bt[:, 1, 4]
        pan["ours_minus_gut_think_20"] = [float(np.mean(pan["acc"]["cascade_cal"][4]) - pan["acc"]["gut_think"][4]),
                                          float(np.percentile(d, 2.5)), float(np.percentile(d, 97.5))]
        d = bt[:, 0, 4] - pan["fixed"]["think_1024"]["acc"]
        pan["ours20_minus_thinkall_point"] = float(pan["acc"]["cascade_cal"][4] - pan["fixed"]["think_1024"]["acc"])
        # label sweep: average over (judge, benchmark) rows that have each size
        labs = {}
        for n in ("10", "25", "50", "100", "200"):
            rr = [r["labels"][n] for r in rows if n in r["labels"]]
            if len(rr) == len(rows):
                labs[n] = {p: float(np.mean([x[p] for x in rr])) for p in rr[0]}
        pan["labels"] = labs
        pan["gut_think_20"] = pan["acc"]["gut_think"][4]
        res[f"{s}|{k}"] = pan
    return res


def frontier(pan):
    """Share of other policies' points at which ours (interpolated at the same cost) is at least as accurate."""
    xo, yo = np.array(pan["cost"]["cascade_cal"]), np.array(pan["acc"]["cascade_cal"])
    o = np.argsort(xo)
    win = tot = 0
    for p in ("gut_think", "router_think", "probe_think", "random_think"):
        for x, y in zip(pan["cost"][p], pan["acc"][p]):
            tot += 1
            win += np.interp(x, xo[o], yo[o]) >= y - 0.002
    return win / tot


if __name__ == "__main__":
    res = aggregate()
    for key, pan in res.items():
        a, c = pan["acc"], pan["cost"]
        best = int(np.argmax(a["cascade_cal"]))
        print(f"\n== {key}  benches {pan['benches']}")
        print(f"  q=0: ours {a['cascade_cal'][0]:.3f} gut {a['gut_think'][0]:.3f} probe {a['probe_think'][0]:.3f}")
        print(f"  20%: ours {a['cascade_cal'][4]:.3f} (cost {c['cascade_cal'][4]:.2f}) gut->think {a['gut_think'][4]:.3f} "
              f"router {a['router_think'][4]:.3f} probe->think {a['probe_think'][4]:.3f} random {a['random_think'][4]:.3f}")
        print(f"  ours - gut->think @20%: {pan['ours_minus_gut_think_20']}")
        print(f"  best ours {a['cascade_cal'][best]:.3f} at q={pan['qs'][best]} cost {c['cascade_cal'][best]:.2f}")
        print("  think-all:", {f: (round(v['acc'], 3), round(v['cost'], 2)) for f, v in pan["fixed"].items()})
        print(f"  frontier share {frontier(pan):.2f}")
        print("  ours by q:", [round(x, 3) for x in a["cascade_cal"]])
        print("  cost by q:", [round(x, 2) for x in c["cascade_cal"]])
        print("  labels:", {n: {p: round(v, 3) for p, v in d.items() if p != 'n_lab'} for n, d in pan["labels"].items()})
    json.dump(res, open(HERE / "results" / "cost_panels.json", "w"))
