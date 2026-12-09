"""HA1HN page review (Nov 30, 2026): independent recompute of the numbers on overturn/wrhpage/stage4/page/findings.py. $0, saved data only.
Post hoc. Own code: sklearn logistic cut-off (C=1, same objective as the frozen fit, different solver), own question-cluster bootstrap
(B = 2,000, seed 4747). Does not import steer_checks.py or build_stage4_gutcheck.py.
Run from interp_oct17:  ../.venv/bin/python -W ignore ../paper/v2/recompute/ha1hn_page_checks.py > ../paper/v2/recompute/ha1hn_page_checks.txt
"""
import glob, json
import numpy as np, pandas as pd
from sklearn.linear_model import LogisticRegression

B, SEED = 2000, 4747


def cut_of(g, y):
    g = np.asarray(g, float); y = np.asarray(y, int); ok = np.isfinite(g); g, y = g[ok], y[ok]
    if len(set(y)) < 2: return 0.0
    m = LogisticRegression(C=1.0, tol=1e-10, max_iter=1000).fit(g[:, None], y); b, a = m.coef_[0, 0], m.intercept_[0]
    return -a / b if b > 0 else 0.0


def first_labels(pattern):
    out = {}
    for f in sorted(glob.glob(pattern)):
        for line in open(f):
            try: x = json.loads(line)
            except Exception: continue
            lab = str(x.get("label", "")).strip().upper()
            if lab in ("REASONING", "HOLISTIC", "MIXED") and x.get("uid") and x["uid"] not in out: out[x["uid"]] = lab
    return out


def boot_w(q, rng):
    u, inv = np.unique(np.asarray(q), return_inverse=True)
    return rng.multinomial(len(u), np.full(len(u), 1 / len(u)), size=B)[:, inv].astype(float)


def mean_ci(x, q, rng):
    x = np.asarray(x, float); W = boot_w(q, rng); d = (W * x).sum(1) / W.sum(1)
    return 100 * x.mean(), 100 * np.percentile(d, 2.5), 100 * np.percentile(d, 97.5)


def diff_ci(x, q, a, rng):
    x = np.asarray(x, float); a = np.asarray(a, bool); W = boot_w(q, rng)
    f = lambda w: (w * x * a).sum(-1) / (w * a).sum(-1) - (w * x * ~a).sum(-1) / (w * ~a).sum(-1)  # noqa: E731
    d = f(W); return 100 * f(np.ones(len(x))), 100 * np.percentile(d, 2.5), 100 * np.percentile(d, 97.5)


f3 = lambda t: f"{t[0]:+.2f} [{t[1]:+.2f}, {t[2]:+.2f}]"  # noqa: E731


def frame(R, keys, labs):
    cal = R[R.split == "cal"]; cuts = {k: cut_of(s.g, s.gold) for k, s in cal.groupby(keys)}
    T = R[(R.split == "test") & R.r.notna()].copy().reset_index(drop=True)
    T["cut"] = [cuts.get(k, 0.0) for k in zip(*[T[c] for c in keys])]
    T["tg"] = np.where(np.isfinite(T.g), (T.g > T.cut).astype(int), 0)
    T["okT"] = (T.tg == T.gold).astype(int); T["okR"] = (T.r.astype(int) == T.gold).astype(int)
    T["lab"] = T.uid.map(labs); T["hol"] = T.lab.eq("HOLISTIC")
    return T, cuts


rng = np.random.default_rng(SEED)
print("HA1HN independent recompute of page numbers (post hoc)\n")

# ---------------- new calls (Track R, six new benchmarks)
R = pd.read_parquet("overturn/freshroute/R/reads.parquet"); R = R[R.in_primary].copy()
labN = first_labels("overturn/freshroute/R/labels/B*.jsonl")
T, cutsN = frame(R, ["source", "juror", "bench"], labN)
print(f"NEW: test calls {len(T)}, cal cells {len(cutsN)} with {R[R.split=='cal'].groupby(['source','juror','bench']).size().unique().tolist()} labels each,"
      f" unlabelled test uids {T.lab.isna().sum()}, jurors {T.juror.value_counts().to_dict()}")
for k, m in (("checkable", ~T.hol), ("holistic", T.hol)):
    S = T[m]; q = S.qcluster.values
    print(f"  {k:9s} n {len(S):4d}  tuned {f3(mean_ci(S.okT, q, rng))}  reasoned {f3(mean_ci(S.okR, q, rng))}  gain {f3(mean_ci(S.okR - S.okT, q, rng))}"
          f"  fixed {int(((S.okT==0)&(S.okR==1)).sum())}  broken {int(((S.okT==1)&(S.okR==0)).sum())}"
          f"  gut errors {int((S.okT==0).sum())}")
print(f"  split (checkable minus holistic gain) {f3(diff_ci((T.okR - T.okT).values, T.qcluster.values, ~T.hol.values, rng))}")
for j, S in T.groupby("juror"):
    print(f"  judge {j:13s} n {len(S):4d}  split {f3(diff_ci((S.okR - S.okT).values, S.qcluster.values, ~S.hol.values, rng))}")
S = T[T.bench != "sciarena"]
print(f"  without SciArena  n {len(S)}  split {f3(diff_ci((S.okR - S.okT).values, S.qcluster.values, ~S.hol.values, rng))}"
      f"  holistic fixed {int(((S.okT==0)&(S.okR==1)&S.hol).sum())} broken {int(((S.okT==1)&(S.okR==0)&S.hol).sum())} of {int(S.hol.sum())}")
H = T[T.hol]; x = ((H.okT == 0) & (H.okR == 1)).astype(int) - ((H.okT == 1) & (H.okR == 0)).astype(int)
print(f"  holistic fixed minus broken, share of calls {f3(mean_ci(x, H.qcluster.values, rng))}")
print(f"  holistic share of calls {T.hol.mean():.3f}; holistic calls on SciArena {int((H.bench=='sciarena').sum())} of {len(H)}")
print(f"  gpt-5.4-mini cut-offs: all zero (untuned) = {all(c == 0.0 for k, c in cutsN.items() if 'mini' in str(k))}, cells with a cut {sorted(set(k[1] for k in cutsN))}")

# ---------------- development (checkroute, the 14)
D = pd.read_parquet("overturn/checkroute/data/reads_all.parquet"); D = D[D.in_primary].copy(); D["cell"] = D.source + ":" + D.subset
labD = first_labels("overturn/checkroute/labels/B*.jsonl")
E, cutsD = frame(D, ["juror", "cell"], labD)
cal_n = D[D.split == "cal"].groupby(["juror", "cell"]).size()
print(f"\nDEV: test calls {len(E)}, cal labels per cell min {cal_n.min()} median {int(cal_n.median())} max {cal_n.max()}, unlabelled test uids {E.lab.isna().sum()},"
      f" jurors {E.juror.value_counts().to_dict()}, benchmarks {E.bench.nunique()}")
for k, m in (("checkable", ~E.hol), ("holistic", E.hol)):
    S = E[m]; q = S.qcluster.values
    fx = ((S.okT == 0) & (S.okR == 1)).astype(int); br = ((S.okT == 1) & (S.okR == 0)).astype(int)
    print(f"  {k:9s} n {len(S):5d}  gain {f3(mean_ci(S.okR - S.okT, q, rng))}  fixed {fx.sum()}  broken {br.sum()}  fixed minus broken {f3(mean_ci(fx - br, q, rng))}"
          f"  fix rate {100*fx.sum()/(S.okT==0).sum():.1f}%  break rate {100*br.sum()/(S.okT==1).sum():.1f}%")
print(f"  holistic share of calls {E.hol.mean():.3f}")

# ---------------- context tiles
inv = pd.read_csv("overturn/wrhpage/stage4/results/gutcheck_inventory.csv")
print(f"\nTILES: built calls {len(E)} (tile 26,197), new calls {len(T)} (tile 1,770), total {len(E)+len(T)}, Nemotron calls {int((E.juror=='nemoS').sum())}"
      f", benchmarks {E.bench.nunique()} + {T.bench.nunique()}, judges {sorted(set(E.juror) | set(T.juror))}")
print(f"  distinct labelled uids: dev {len(set(D.uid) & set(labD))} of {D.uid.nunique()}, new {len(set(R.uid) & set(labN))} of {R.uid.nunique()},"
      f" sum {len(set(D.uid) & set(labD)) + len(set(R.uid) & set(labN))}; inventory set_units {inv.drop_duplicates('set').set_index('set').set_units.to_dict()}")
for p in ("overturn/checkroute/data/ana_reliability.json", "overturn/freshroute/R/out/ana_reliability.json"):
    j = json.load(open(p)); print(f"  {p}: n {j['n']} kappa_2way {j['kappa_2way']}")

# ---------------- routing (card F, takeaway 03) and JC
rt = pd.read_csv("overturn/freshroute/R/out/ana_routing.csv").set_index("group").loc["pooled"]
print(f"\nROUTING new pooled: CLAUDE {rt['CLAUDE-ROUTE_minus_ALWAYS']} saves {rt['tokens_saved_CLAUDE']}, METADATA {rt['METADATA_minus_ALWAYS']} saves"
      f" {rt['tokens_saved_METADATA']}, RANDOM {rt['RANDOM_minus_ALWAYS']} saves {rt['tokens_saved_RANDOM']}, CLAUDE minus RANDOM {rt['CLAUDE_minus_RANDOM']}")
js = json.load(open("overturn/freshroute/JC/out/summary.json"))
print(f"JC summary.json top keys: {list(js)[:12]}")
jr = pd.read_csv("overturn/freshroute/JC/out/routing.csv")
print(f"JC routing.csv columns: {jr.columns.tolist()[:14]}")
print(jr[jr.iloc[:, 0].astype(str).str.contains("pooled|all", case=False)].head(8).to_string()[:3000])

# ---------------- difficulty and expert answer (cards C, D)
ac = pd.read_csv("overturn/gutaxes/A/out/a_contrasts.csv").set_index("contrast")
print(f"\nDIFFICULTY gutaxes/A a_contrasts: D@30 - C@30 {ac.loc['D@30 - C@30','value']}, CD@30 - C@30 {ac.loc['CD@30 - C@30','value']},"
      f" C@30 - RANDOM@30 {ac.loc['C@30 - RANDOM@30','value']}; a_summary n_rows {json.load(open('overturn/gutaxes/A/out/a_summary.json')).get('n_rows')}")
sh = pd.read_csv("overturn/wrhpage/stage4/results/difficulty_accuracy.csv")
print(sh[["item_class", "difficulty", "items", "reads", "tuned", "reasoned", "gain", "gain_lo", "gain_hi"]].round(4).to_string())
bj = json.load(open("overturn/gutaxes/B/out/b_conf_summary.json"))
print(f"EXPERT ANSWER b_conf_summary keys: {list(bj)[:10]}")
