"""AUD extra checks (exploratory, not in the frozen protocol): CLAUDE - TOPIC off the failed set and without LegalBench,
and a matched-rate random routing baseline within each benchmark (same HOLISTIC share, items drawn at random)."""
import os, json
import numpy as np, pandas as pd
os.chdir(os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
T = pd.read_parquet("audit_work/T_audit.parquet")
FAILED = ["financebench", "healthbench", "helpsteer3", "judgebench", "legalbench", "mtbench", "ppe", "xstest"]
NB = 2000
def ci(x, q, seed=1):
    codes, uq = pd.factorize(q); nc = len(uq); sn = np.bincount(codes, weights=x, minlength=nc); sd = np.bincount(codes, minlength=nc).astype(float)
    C = np.random.default_rng(seed).multinomial(nc, np.full(nc, 1 / nc), size=NB); v = (C @ sn) / (C @ sd)
    return [round(100 * x.mean(), 2), round(100 * np.percentile(v, 2.5), 2), round(100 * np.percentile(v, 97.5), 2)]
out = {}
d = lambda S: ci((S.ok_claude - S.ok_topic).values, S.qcluster.values)  # noqa: E731
out["claude_m_topic_not_failed"] = d(T[~T.bench.isin(FAILED)])
out["claude_m_topic_failed_no_legal"] = d(T[T.bench.isin(FAILED) & (T.bench != "legalbench")])
out["claude_m_topic_failed_no_legal_fin_judge"] = d(T[T.bench.isin(FAILED) & ~T.bench.isin(["legalbench", "financebench", "judgebench"])])
# matched-rate random routing: within each benchmark, route a random set of items (same count as Claude's HOLISTIC items) to the tuned gut
rng = np.random.default_rng(7); items = T.drop_duplicates("item_key")[["bench", "item_key", "hol"]]
acc_c = T.ok_claude.mean(); draws = []; tok_draws = []
tok = T.tok.values
for _ in range(500):
    pick = set()
    for b, G in items.groupby("bench"):
        k = int(G.hol.sum())
        if k: pick |= set(rng.choice(G.item_key.values, k, replace=False))
    m = T.item_key.isin(pick).values
    draws.append(np.where(m, T.ok_tg, T.ok_r).mean()); tok_draws.append((tok * m).sum() / tok.sum())
draws = np.array(draws)
out["random_matched_acc_mean"] = round(100 * draws.mean(), 2); out["random_matched_acc_2.5_97.5"] = [round(100 * np.percentile(draws, 2.5), 2), round(100 * np.percentile(draws, 97.5), 2)]
out["claude_acc"] = round(100 * acc_c, 2); out["claude_minus_random_matched"] = round(100 * (acc_c - draws.mean()), 2)
out["random_matched_tokens_saved_mean"] = round(100 * np.mean(tok_draws), 2)
out["always_acc"] = round(100 * T.ok_r.mean(), 2)
# share of the Claude - ALWAYS loss by benchmark (rows x diff)
loss = T.assign(dd=T.ok_claude - T.ok_r).groupby("bench").dd.sum() / len(T) * 100
out["claude_m_always_contrib_by_bench"] = loss.round(3).to_dict()
json.dump(out, open("audit_work/extra.json", "w"), indent=1); print(json.dumps(out, indent=1))

# within-benchmark (stratified) REASONING - HOLISTIC gain contrast: row-weighted mean of per-benchmark contrasts, benchmarks with both classes
both = [b for b, G in T.groupby("bench") if G[G.hol].item_key.nunique() >= 50 and (~G.hol).any()]
def strat(TT, W=None):
    num = 0; den = 0
    for b in both:
        G = TT[TT.bench == b]; x = G.ok_r - G.ok_tg; n = len(G)
        num += n * (x[~G.hol].mean() - x[G.hol].mean()); den += n
    return num / den
pt_ = strat(T)
rng = np.random.default_rng(11); qs = T.qcluster.unique(); vals = []
Tq = {q: g for q, g in T.groupby("qcluster")}
for _ in range(300):
    pick = rng.choice(qs, len(qs)); vals.append(strat(pd.concat([Tq[q] for q in pick])))
out2 = dict(within_bench_contrast=[round(100 * pt_, 2), round(100 * np.percentile(vals, 2.5), 2), round(100 * np.percentile(vals, 97.5), 2)], benches=both, B=300)
json.dump(out2, open("audit_work/extra_within.json", "w"), indent=1); print(out2)
