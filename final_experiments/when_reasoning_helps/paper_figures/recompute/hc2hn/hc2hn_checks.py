"""HC2HN (Nov 30, 2026, $0, post hoc): independent check of the numbers HC1FIX added to the page.
Own estimator on the frozen per-row gain column (x2_test.parquet 'gain' = reasoned ok minus bagged tuned-gut ok),
class means, question-cluster bootstrap with my own seed (B = 2,000). Points must match results.json exactly."""
import json
from pathlib import Path
import numpy as np, pandas as pd
IP = Path(__file__).resolve().parents[4] / "interp_oct17"
FZ = IP / "overturn/robustrun/freeze"
T = pd.read_parquet(FZ / "out_a/x2_test.parquet")
R = json.load(open(FZ / "out_a/results.json"))
N = pd.read_csv(IP / "overturn/wrhpage/stage4/results/robust_notes.csv").set_index("key")
rng = np.random.default_rng(4202611)
print("columns:", [c for c in T.columns if c in ("judge", "source", "klass", "gain", "qcluster", "vs_qwen36", "uid")])
print("judges:", T.judge.value_counts().to_dict())

def boot(d, B=2000):
    c = (d["klass"] == "CHECK").to_numpy().astype(float)
    cl = d["qcluster"].astype("category").cat.codes.to_numpy(); nC = cl.max() + 1
    g = d["gain"].to_numpy(float)
    def est(w):
        wc, wh = w * c, w * (1 - c)
        a, b = (wc * g).sum() / wc.sum(), (wh * g).sum() / wh.sum()
        return np.array([a, b, a - b]) * 100
    pt = est(np.ones(len(d)))
    bs = np.array([est(np.bincount(rng.integers(0, nC, nC), minlength=nC)[cl].astype(float)) for _ in range(B)])
    return pt, np.percentile(bs, 2.5, 0), np.percentile(bs, 97.5, 0)

# 1. card A's 4.6 and the pooled split
pt, lo, hi = boot(T)
print(f"open pooled: checkable {pt[0]:.3f} [{lo[0]:.2f}, {hi[0]:.2f}], holistic {pt[1]:.3f}, split {pt[2]:.3f} [{lo[2]:.2f}, {hi[2]:.2f}]")
# 2. gpt-oss split (both gpt-oss judges, all items)
go = T[T.judge.str.startswith("oss")]
pt, lo, hi = boot(go); J = R["x2"]["primary"]["P1a"]["gpt_oss"]["S"]
print(f"gpt-oss split mine {pt[2]:.3f} [{lo[2]:.2f}, {hi[2]:.2f}] | frozen {J['pt']} [{J['lo']}, {J['hi']}] | csv {N.loc['gpt_oss_S','gain']}")
assert abs(pt[2] - J["pt"]) < 5e-4
print("gpt-oss rows by class:", go.klass.value_counts().to_dict())
# 3. Qwen3.6 SmallMath gain by contest side
q = T[(T.judge == "q36") & (T.source == "sm")]
m = (100 * q.groupby("vs_qwen36").gain.mean()).round(3).to_dict(); n = q.groupby("vs_qwen36").size().to_dict()
print("q36 SmallMath gain by side:", m, n)
assert abs(m["before"] - N.loc["q36_sm_before", "gain"]) < 5e-3 and abs(m["after"] - N.loc["q36_sm_after", "gain"]) < 5e-3
for side in ("before", "after"):
    d = q[q.vs_qwen36 == side]; cl = d["qcluster"].astype("category").cat.codes.to_numpy(); nC = cl.max() + 1; g = d.gain.to_numpy(float)
    bs = [100 * np.average(g, weights=np.bincount(rng.integers(0, nC, nC), minlength=nC)[cl]) for _ in range(2000)]
    print(f"  q36 {side}: {100*g.mean():.2f} [{np.percentile(bs,2.5):.2f}, {np.percentile(bs,97.5):.2f}]")
# post hoc: q36 before minus after
d = q[q.vs_qwen36.isin(["before", "after"])]
diffs = []
for _ in range(2000):
    s = d.groupby("vs_qwen36").gain.apply(lambda x: x.sample(len(x), replace=True, random_state=int(rng.integers(1e9))).mean())
    diffs.append(100 * (s["after"] - s["before"]))
print(f"  q36 after minus before (post hoc, item bootstrap): {m['after']-m['before']:+.2f} [{np.percentile(diffs,2.5):+.2f}, {np.percentile(diffs,97.5):+.2f}]")
# 4. contest-date counts
I = pd.read_parquet(IP / "overturn/robustrun/X2/sm_items.parquet"); t = I[I.split == "test"]
print("test vs_qwen36:", t.vs_qwen36.value_counts().to_dict(), "| X4 math vs_frontier:", t[t.x4].vs_frontier.value_counts().to_dict())
print("earliest test date_lo:", t.date_lo.min(), "(gpt-oss weights Aug 5, 2025)")
# 5. SmallMath share of the checkable gain
c = T[T.klass == "CHECK"]
print("SmallMath share of open checkable rows:", round((c.source == "sm").mean(), 3),
      "| SmallMath share of summed checkable gain:", round(c[c.source == "sm"].gain.sum() / c.gain.sum(), 3))
