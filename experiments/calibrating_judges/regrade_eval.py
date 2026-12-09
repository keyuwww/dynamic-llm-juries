#!/usr/bin/env python
"""Score the re-grade fix (regrade.py) on BFF, Qwen3.5-4B / 9B. Saved records + the re-grade outputs (results_regrade/<model>__regrade.jsonl).
Gated answers = finished grades that contradict the judge's first own solve (as regrade_jobs.json). Policies, accuracy vs the human label:
  cheap alone | flip every gated grade | RE-GRADE: gated grades replaced by the re-grade verdict (unparsed -> original grade), no stronger judge |
  escalate every gated (and unfinished) grade to the stronger judge (top-3 pool vote) | re-grade, then escalate only gated answers whose re-grade kept the original grade.
Pre-registered primary test: RE-GRADE beats cheap alone, 95% paired bootstrap CI (over questions) above 0, for at least 1 of the 2 judges."""
import json, sys, numpy as np, pandas as pd
TG = json.load(open("targets/strong_judge_correct.json")); jobs = json.load(open("regrade_jobs.json")); rd = sys.argv[1] if len(sys.argv) > 1 else "results_regrade"
G_ = pd.read_csv("local_results/Qwen3.5-4B__bff__uncertainty__n1_t0.0/Qwen3.5-4B__bff__uncertainty__n1_t0.0_items.csv", dtype=str).set_index("item_id").group
rows = []
for J in ["Qwen3.5-4B", "Qwen3.5-9B"]:
    try: Rg = pd.read_json(f"{rd}/{J}__regrade.jsonl", lines=True, dtype={"item_id": str}).set_index("item_id")
    except (FileNotFoundError, ValueError): print(f"{J}: no re-grade file yet"); continue
    L = pd.read_json(f"local_results/{J}__bff__uncertainty__n1_t0.0/{J}__bff__uncertainty__n1_t0.0_gen.jsonl", lines=True, dtype={"item_id": str}).set_index("item_id")
    it = L.index.values; y = L.gold.values.astype(int); fin = L.verdict.notna().values; v = np.where(fin, L.verdict.fillna(0).values, -1)
    gate = np.isin(it, [j["item_id"] for j in jobs[J]]); done = np.isin(it, Rg.index); m = gate & done
    if m.sum() < gate.sum(): print(f"{J}: only {m.sum()} of {gate.sum()} gated answers re-graded; scoring those only"); keep = ~gate | done; it, y, fin, v, gate, m = it[keep], y[keep], fin[keep], v[keep], gate[keep], m[keep]
    rv = np.array([Rg.verdict.get(i, np.nan) for i in it], dtype=float); rv = np.where(np.isnan(rv), v, rv)
    oh = np.array([TG[J]["bff"][i] for i in it]); ok = lambda pred: (pred == y).astype(float)
    P = {"cheap alone": ok(v), "flip gated": ok(np.where(m, 1 - v, v)), "RE-GRADE (no stronger judge)": ok(np.where(m, rv, v))}
    esc = m | ~fin; P["escalate gated + unfinished"] = np.where(esc, oh, ok(v))
    kept = m & (rv == v); P["re-grade, escalate if unchanged"] = np.where(kept | ~fin, oh, ok(np.where(m, rv, v)))
    g = G_.reindex(it).fillna("x").values + np.array([i.split("-t")[1] for i in it]); gi = {x: np.where(g == x)[0] for x in np.unique(g)}; ug = np.array(list(gi)); rb = np.random.default_rng(7)
    B = [np.concatenate([gi[x] for x in rb.choice(ug, len(ug))]) for _ in range(1000)]
    ci = lambda a_, b_: np.percentile([(P[a_][ix] - P[b_][ix]).mean() * 100 for ix in B], [2.5, 97.5])
    for k, p in P.items(): rows.append(dict(judge=J, policy=k, accuracy=p.mean() * 100, escalated_pct=(esc.mean() if k.startswith("escalate") else (kept | ~fin).mean() if "unchanged" in k else 0) * 100))
    for a_, b_ in [("RE-GRADE (no stronger judge)", "cheap alone"), ("RE-GRADE (no stronger judge)", "flip gated")]:
        lo, hi = ci(a_, b_); rows.append(dict(judge=J, policy=f"{a_} - {b_}", accuracy=(P[a_] - P[b_]).mean() * 100, ci=f"[{lo:+.1f}, {hi:+.1f}]"))
    print(f"{J}: {m.sum()} gated re-graded; re-grade changed the grade on {(rv[m] != v[m]).mean() * 100:.0f}%; of the changed, {ok(rv)[m & (rv != v)].mean() * 100:.0f}% now right"
          f" (originally right on gated: {ok(v)[m].mean() * 100:.0f}%)")
pd.set_option("display.width", 200); print(pd.DataFrame(rows).round(1).to_string(index=False))
