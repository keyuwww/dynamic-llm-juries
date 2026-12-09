"""AUD (answer ids are per site, so keyed by site): SE gold check from the raw API pull. For every pair, find the winner and loser answers by id in se_raw, check the winner has
the higher score, and check goldA points at the response whose text came from the winner (html stripped, first 200 chars compared)."""
import json, glob, os, re, html, sys
import pandas as pd, numpy as np
sys.path.insert(0, os.path.dirname(__file__)); from alib import P  # noqa
SE = pd.read_parquet(f"{P}/X2/se_items.parquet"); I = pd.read_csv(f"{P}/freeze/items_a.csv", keep_default_na=False).set_index("uid")
ans = {}
for f in glob.glob(f"{P}/X2/se_raw/*/*.json"):
    try: d = json.load(open(f))
    except Exception: continue
    items = d.get("items", d if isinstance(d, list) else [])
    for q in items:
        for a in (q.get("answers") or []): ans[(f.split("/")[-2], a.get("answer_id"))] = a
print("answers in raw pull", len(ans))
norm = lambda s: re.sub(r"\s+", " ", re.sub(r"<[^>]+>", " ", html.unescape(s or ""))).strip().lower()
ok = bad = miss = sc_bad = 0
for r in SE.itertuples():
    w, l = ans.get((r.subset, int(r.w_answer_id))), ans.get((r.subset, int(r.l_answer_id)))
    if w is None or l is None: miss += 1; continue
    sc_bad += int(not (w["score"] > l["score"]))
    wa = norm(w.get("body_markdown") or w.get("body")); ra = norm(r.response_a); rb = norm(r.response_b)
    gA = int(I.loc[r.uid, "goldA"]); sim = lambda x, y: len(set(x.split()) & set(y.split())) / max(1, len(set(x.split()) | set(y.split())))
    pickA = sim(wa, ra) > sim(wa, rb)
    ok += int(pickA == (gA == 1)); bad += int(pickA != (gA == 1))
print(f"pairs {len(SE)}; matched {ok + bad}; goldA agrees with the winner's text {ok}, disagrees {bad}; missing in raw {miss}; winner score not above loser {sc_bad}")
# detail on the disagreements
rows = []
for r in SE.itertuples():
    w, l = ans[(r.subset, int(r.w_answer_id))], ans[(r.subset, int(r.l_answer_id))]
    wa = norm(w.get("body_markdown") or w.get("body")); ra = norm(r.response_a); rb = norm(r.response_b)
    sim = lambda x, y: len(set(x.split()) & set(y.split())) / max(1, len(set(x.split()) | set(y.split())))
    gA = int(I.loc[r.uid, "goldA"]); pickA = sim(wa, ra) > sim(wa, rb)
    if pickA != (gA == 1) or not (w["score"] > l["score"]):
        rows.append(dict(uid=r.uid, rule=r.rule, w_score=r.w_score, l_score=r.l_score, raw_w=w["score"], raw_l=l["score"], simA=round(sim(wa, ra), 2), simB=round(sim(wa, rb), 2), goldA=gA,
                         role=I.loc[r.uid, "read_x2"], x4=I.loc[r.uid, "x4"]))
D = pd.DataFrame(rows); print(D.to_string())
