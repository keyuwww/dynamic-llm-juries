"""Print 20 raw transcripts for the hand read (C1). $0. Picks by hash: 8 CHECK low != med, 4 HOL low != med, 3 agreements, 2 medium
length stops, 3 duplicate flips. Writes out/handread.txt."""
import hashlib, json, os
import pandas as pd
ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "../../../..")); os.chdir(ROOT)
W = "overturn/gutpaper/promote/C1"; h = lambda s: hashlib.sha256(s.encode()).hexdigest()  # noqa: E731
rows = lambda p: {json.loads(l)["item_id"]: json.loads(l) for l in open(p) if l.strip()}  # noqa: E731
It = {json.loads(l)["id"]: json.loads(l) for l in open(f"{W}/data/items.jsonl")}
Rw = pd.read_csv(f"{W}/out/rows.csv"); Rw["hh"] = [h(f"C1:hand:{j}|{i}") for j, i in zip(Rw.judge, Rw.id)]; Rw = Rw.sort_values("hh")
T = {(j, a): rows(f"{W}/data/raw/{j}__{a}.jsonl") for j in ("oss20", "oss120") for a in ("low", "med", "low_t07")}
pick = []
pick += [("CHECK low!=med", r) for r in Rw[(Rw.klass == "CHECK") & (Rw.low_v != Rw.med_v)].head(8).itertuples()]
pick += [("HOL low!=med", r) for r in Rw[(Rw.klass == "HOL") & (Rw.low_v != Rw.med_v)].head(4).itertuples()]
pick += [("agree", r) for r in Rw[Rw.low_v == Rw.med_v].head(3).itertuples()]
pick += [("med length stop", r) for r in Rw[Rw.med_finish == "length"].head(2).itertuples()]
fl = [r for r in Rw.itertuples() if r.id in T[(r.judge, "low_t07")] and T[(r.judge, "low_t07")][r.id]["v"] != T[(r.judge, "low")][r.id]["v"]]
pick += [("dup flip", r) for r in fl[:3]]
def clip(s, n): s = s or ""; return s if len(s) <= n else s[:n // 2] + "\n[...]\n" + s[-n // 2:]
with open(f"{W}/out/handread.txt", "w") as f:
    for k, (tag, r) in enumerate(pick):
        x = It[r.id]; q = x.get("question") or x["conv"][0]["content"]
        f.write(f"\n{'=' * 100}\n#{k + 1} [{tag}] {r.judge} {r.id} bench={r.bench} subset={r.subset} gold={r.gold} gut(tuned)={r.tuned} low={r.low_v} med={r.med_v}\n")
        f.write(f"Q: {clip(q, 700)}\n")
        if x["format"] == "absolute": f.write(f"ANSWER: {clip(x['conv'][-1]['content'], 700)}\n")
        else: f.write(f"A: {clip(x['response_a'], 400)}\nB: {clip(x['response_b'], 400)}\n")
        for a in ("low", "med") + (("low_t07",) if tag == "dup flip" else ()):
            t = T[(r.judge, a)].get(r.id, {}); f.write(f"--- {a} (n_out {t.get('n_out')}, finish {t.get('finish')}, v {t.get('v')}):\n{clip(t.get('text'), 1400)}\n")
print(len(pick))
