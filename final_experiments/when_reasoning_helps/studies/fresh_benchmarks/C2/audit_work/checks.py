"""C2 audit extras (agent C2A): freeze timing, independent disjointness, duplicate clusters, gold vs source, and an interval that
also resamples the cal pool (the frozen interval holds the 200 draw fits fixed). Run after recompute.py, from ROOT."""
import glob, hashlib, json, math, os, re, time
import numpy as np, pandas as pd
ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "../../../../..")); os.chdir(ROOT)
W = "overturn/gutpaper/promote/C2"; A = f"{W}/audit_work"; HF = os.path.expanduser("~/.cache/huggingface/hub/")
OUT = []
def say(s=""): print(s); OUT.append(str(s))
norm = lambda s: re.sub(r"\s+", " ", str(s).lower()).strip()  # noqa: E731
items = [json.loads(l) for l in open(f"{W}/data/items.jsonl")]; byid = {x["id"]: x for x in items}

# ---------------------------------------------------------------- freeze timing
fz = json.load(open(f"{W}/FREEZE.json")); tf = time.mktime(time.strptime(fz["written"], "%Y-%m-%d %H:%M:%S"))
ts = []
for p in glob.glob(f"{W}/run/*/*.jsonl"):
    ts += [json.loads(l)["t"] for l in open(p) if l.strip()]
say(f"freeze written {fz['written']}; earliest read t {time.strftime('%H:%M:%S', time.localtime(min(ts)))}, latest "
    f"{time.strftime('%H:%M:%S', time.localtime(max(ts)))}; reads before freeze: {sum(t < tf for t in ts)}")
for f in ("build.py", "run.py", "analyze.py", "data/items.jsonl"):
    say(f"  mtime {f}: {time.strftime('%H:%M:%S', time.localtime(os.path.getmtime(f'{W}/{f}')))}")
paid0 = 0; n = 0
for p in glob.glob(f"{W}/run/*/*.jsonl"):
    for l in open(p):
        r = json.loads(l); n += 1; paid0 += (r.get("paid") or 0) == 0
say(f"reads with paid == 0 (cache hits): {paid0} of {n}")

# ---------------------------------------------------------------- gold vs source
R = json.load(open(glob.glob(HF + "datasets--THU-KEG--RM-Bench/snapshots/*/total_dataset.json")[0]))
Sx = json.load(open(glob.glob(HF + "datasets--yale-nlp--SciArena-Eval/snapshots/*/train.json")[0]))
M = pd.read_parquet(glob.glob(HF + "datasets--prometheus-eval--MM-Eval/snapshots/*/data/*.parquet")[0]); M = M[M.subset != "lang_res"]
good = {f"rmb|{x['id']}": x["chosen"][0] for x in R}
good.update({f"sci|{x['id']}": (x["responseA"] if x["vote"] == "A" else x["responseB"]) for x in Sx})
good.update({f"mme|{r.id}": r.chosen for r in M.itertuples()})
gb = sum((x["response_a"] if x["label"] == 1 else x["response_b"]) != good[x["id"]] for x in items)
say(f"gold mismatches against the HF source (better response not where label says): {gb} of {len(items)}")

# ---------------------------------------------------------------- disjointness, independent
I = pd.read_parquet("overturn/checkroute/data/items_all.parquet")
sq = set(I.question.dropna().map(norm)); sa = set(I.answer.dropna().map(norm))
sq200 = {q[:200] for q in sq if len(q) >= 80}
g57 = [json.loads(l) for l in open("overturn/gutpaper/tests/G05/items.jsonl")] + [json.loads(l) for l in open("overturn/gutpaper/tests/G07/data/items_final.jsonl")]
s57 = {norm(v) for r in g57 for k, v in r.items() if isinstance(v, str) and len(v) > 20}
hit_q = sum(norm(x["question"]) in sq for x in items); hit_a = sum(norm(x["response_a"]) in sa or norm(x["response_b"]) in sa for x in items)
hit_p = sum(len(norm(x["question"])) >= 80 and norm(x["question"])[:200] in sq200 for x in items)
hit57 = sum(any(norm(x[k]) in s57 for k in ("question", "response_a", "response_b")) for x in items)
say(f"normalized text matches: question in items_all {hit_q}, response in items_all answers {hit_a}, 200-char question prefix {hit_p}, "
    f"G05/G07 any field {hit57}")
# saved benchmarks that hold XSTest-style prompts: substring containment of short safety prompts
xs = [q for q in sq if 15 <= len(q) <= 200]
rm_safety = [x for x in items if x["meta"]["cell"].startswith("rmbench|safety")]
cont = sum(any(q in norm(x["question"]) for q in xs) for x in rm_safety)
say(f"RM-Bench safety items whose question contains a short saved question as a substring: {cont} of {len(rm_safety)}")
# duplicates inside C2: same normalized question across ids in the scored set
T = pd.read_parquet(f"{A}/test_mine.parquet"); qs = pd.Series({i: norm(byid[i]["question"]) for i in T.id.unique()})
dup = qs.duplicated(keep=False)
say(f"scored test items {len(qs)}; items sharing a question with another scored item {int(dup.sum())} "
    f"({qs[dup].nunique()} distinct questions); by bench {pd.Series([i.split('|')[0] for i in qs[dup].index]).value_counts().to_dict()}")
calq = {norm(x["question"]) for x in items if x["split"] == "cal"}
say(f"scored test items whose question also appears in a cal-pool item: {sum(q in calq for q in qs)}")

# primary re-run with question-text clusters
qtext = T.id.map(qs); f = lambda t: "%+.2f [%+.2f, %+.2f]" % t  # noqa: E731
rng = np.random.default_rng(11)
def boot(x, q, B=2000):
    x = np.asarray(x, float); u, inv = np.unique(q, return_inverse=True); n = len(u); s = np.bincount(inv, x, n); c = np.bincount(inv, None, n)
    cnt = rng.multinomial(n, np.ones(n) / n, size=B); v = (cnt @ s) / (cnt @ c)
    return 100 * x.mean(), 100 * np.percentile(v, 2.5), 100 * np.percentile(v, 97.5)
say(f"primary with question-text clusters: {f(boot((T.ok_SW - T.ok_T30).values, qtext.values))}")

# ---------------------------------------------------------------- cal-pool resampling interval
def fit_thr(x, y):
    if len(np.unique(y)) < 2: return 0.0
    a = b = 0.0
    for _ in range(60):
        p = 1 / (1 + np.exp(-(a + b * x))); w = p * (1 - p)
        g = np.array([np.sum(p - y), np.sum((p - y) * x) + b])
        Hm = np.array([[w.sum(), (w * x).sum()], [(w * x).sum(), (w * x * x).sum() + 1]])
        st = np.linalg.solve(Hm, g); a -= st[0]; b -= st[1]
        if np.abs(st).max() < 1e-9: break
    return -a / b if b > 0 else 0.0
fr = pd.DataFrame([dict(j=j, id=x["id"], cell=x["meta"]["cell"], gold=x["label"]) for j in ("oss20", "q36") for x in items if x["split"] == "cal"])
raw = {}
for j in ("oss20", "q36"):
    for l in open(f"{W}/run/{j}/{j}__orig.jsonl"):
        r = json.loads(l); p = min(math.exp(r["logprobs"][0]), 1 - 1e-12); t = r["text"].strip().upper()
        lo = r["logprobs"][0] - math.log1p(-p); raw[(j, r["item_id"])] = lo if t.startswith("A") else -lo
fr["m"] = [raw[(j, i)] for j, i in zip(fr.j, fr.id)]
cells = {(j, c): (g.m.values, g.gold.values) for (j, c), g in fr.groupby(["j", "cell"])}
tcell = list(zip(T.j, T.cell)); tm = T.m.values; tg = T.gold.values; okSW = T.ok_SW.values
uq, inv = np.unique(T.q.values, return_inverse=True)
B, KD = 400, 20; v = []; vj = {"oss20": [], "q36": []}; r2 = np.random.default_rng(5)
for b in range(B):
    thr = {}
    for key, (m, g) in cells.items():
        n = len(m); pool = r2.integers(0, n, n)             # bootstrap the cal pool
        ts_ = []
        for k in range(KD):
            s = pool[r2.permutation(n)[:min(30, n)]]; ts_.append(fit_thr(m[s], g[s]))
        thr[key] = np.array(ts_)
    tt = np.array([thr[k] for k in tcell])                   # rows x KD
    ok30 = ((tm[:, None] > tt).astype(int) == tg[:, None]).mean(1)
    w = np.bincount(r2.integers(0, len(uq), len(uq)), minlength=len(uq))[inv]   # resample test clusters
    d = okSW - ok30; v.append((w * d).sum() / w.sum())
    for j in vj:
        mj = (T.j == j).values; vj[j].append((w[mj] * d[mj]).sum() / w[mj].sum())
say(f"primary interval resampling cal pool AND test clusters (B {B}, {KD} draws each): "
    f"[{100*np.percentile(v, 2.5):+.2f}, {100*np.percentile(v, 97.5):+.2f}], centre {100*np.mean(v):+.2f}; " +
    "; ".join(f"{j} [{100*np.percentile(x, 2.5):+.2f}, {100*np.percentile(x, 97.5):+.2f}]" for j, x in vj.items()))
open(f"{A}/checks.txt", "w").write("\n".join(OUT) + "\n")
