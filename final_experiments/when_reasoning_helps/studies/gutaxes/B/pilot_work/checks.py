"""$0 pilot checks beyond the frozen gate (BPIL, Nov 25). Not frozen code; reads B/raw only, writes B/pilot_work/checks.json.
1. prompts sent: rebuild every pilot job, recompute its cache key, and match it to the key stored in the raw row (so the sent prompt
   is the rebuilt one: one block for reference cells, none for no-reference cells, right before the final line);
2. leakage: no item id, qid, gold word or benchmark name in any prompt; the reference vs the label on the pilot items;
3. reference used: share of reasoned R1 traces that quote or mention the reference;
4. descriptive pilot accuracies (cal items, raw gut, so no in-sample threshold), placebo, tokens, bridge to saved reads;
5. real dollars: meter delta, GXB ledger, other teams' ledger rows in the window; projection of dev and conf from pilot tokens.
Run: ../.venv/bin/python -W ignore overturn/gutaxes/B/pilot_work/checks.py"""
import json, os, re, sys, time, collections
sys.path.insert(0, "overturn/gutaxes/B/code")
import common as C, run as RN, pairs as PR, frozen_b as FB   # noqa: E401
from common import K, S, P
import numpy as np, pandas as pd

items = C.load_items(); byid = {x["id"]: x for x in items}; out = {}

# 1. keys of the sent prompts
km = {}; blk = collections.Counter(); bad_pos = 0; leak = collections.Counter()
NAMES = ["financebench", "finance bench", "ppe", "gpqa", "mmlu", "mmlu-pro", "patronus", "gold_answer", "gold label"]
for j in C.JURORS:
    tk = None if P.family(S.model_of(j)) == "oss" else S.tok(j)
    for cell in C.stage_cells("pilot"):
        jb, nb = RN.jobs(j, cell, items, "pilot", tk); prm = {k: v for k, v in RN.params(j, cell).items() if k != "est_out"}
        want = {S.key("sample", jb_["model"], jb_["prompt"], prm) for jb_ in jb}
        got = {r["key"] for r in K._rows(C.raw(j, cell))}
        km[f"{j}__{cell}"] = dict(jobs=len(jb), unique_keys=len(want), raw_keys=len(got), match=want == got, blocks=nb)
        for jb_ in jb:
            p = jb_["prompt"]; x = byid.get(jb_["item_id"].removesuffix("-sw"), {})
            blk[(C.ARM_OF[cell], p.count(C.REF_HEAD))] += 1
            low = p.lower()
            for s in [x.get("id", ""), x.get("qid", "")] + NAMES:
                if s and (s.lower() in low if s in NAMES else s in p):
                    if s in ("ppe",) and not re.search(r"\bppe\b", low): continue
                    leak[s if s in NAMES else "item id/qid"] += 1
out["keys"] = km; out["keys_all_match"] = all(v["match"] for v in km.values())
out["block_counts_by_arm"] = {f"{a}:{n}": c for (a, n), c in sorted(blk.items())}
out["leak_hits"] = dict(leak)

# 2. reference vs label on the pilot items
cal = [x for x in items if x["bsplit"] == "cal"]
def norm(s): return re.sub(r"[^a-z0-9.]", "", str(s).lower())
ref_stats = collections.defaultdict(lambda: collections.Counter())
for x in cal:
    st = ref_stats[x["subset"]]; st["n"] += 1; st["pl_same"] += int(x["pl_same"])
    if x["format"] == "absolute":
        ans = (x.get("conv") or [{}])[-1].get("content", "") if x.get("conv") else x.get("response_a", "")
        hit = norm(x["ref"]) in norm(ans)
        st[f"ref_in_answer_gold{int(x['label'])}"] += int(hit); st[f"n_gold{int(x['label'])}"] += 1
out["ref_vs_label_pilot"] = {k: dict(v) for k, v in ref_stats.items()}

# 3. reasoned traces that engage the reference
eng = {}
for j in C.JURORS:
    for cell in ("R1", "Rpl", "R0"):
        rows = K._rows(C.raw(j, cell))
        eng[f"{j}__{cell}"] = round(float(np.mean([bool(re.search(r"reference|expert", r.get("text") or "", re.I)) for r in rows])), 3)
out["trace_mentions_reference"] = eng

# 4. descriptive pilot numbers (cal items; raw gut, no fitted threshold)
D = PR.build(items); D = D[D.bsplit == "cal"]; D = FB.score(D); W = FB.wide(D)
def acc(col, G): v = G[col].dropna(); return [round(100 * v.mean(), 1), int(len(v))]
desc = {}
for name, G in [("pooled", W)] + [(f"bench:{b}", g) for b, g in W.groupby("bench")] + [(f"family:{f}", g) for f, g in W.groupby("family")]:
    desc[name] = {c: acc(c, G) for c in ("ok_raw_0", "ok_r_0", "ok_raw_1", "ok_r_1", "ok_raw_pl", "ok_r_pl") if c in G}
out["pilot_raw_acc"] = desc
X = W.dropna(subset=["ok_raw_0", "ok_r_0", "ok_raw_1", "ok_r_1"]); q = X.qcluster.values
out["pilot_raw_contrasts"] = dict(n=len(X), gain0_raw=FB.bt(X.ok_r_0 - X.ok_raw_0, q), gain1_raw=FB.bt(X.ok_r_1 - X.ok_raw_1, q),
                                  A_raw=FB.bt((X.ok_r_0 - X.ok_raw_0) - (X.ok_r_1 - X.ok_raw_1), q), G1_R1_raw=FB.bt(X.ok_raw_1 - X.ok_r_1, q))
Z = W.dropna(subset=["ok_raw_1", "ok_raw_pl"]); Z = Z[~Z.pl_same]
out["pilot_G1_minus_Gpl_raw"] = dict(n=len(Z), est=FB.bt(Z.ok_raw_1 - Z.ok_raw_pl, Z.qcluster.values))
Z = W.dropna(subset=["ok_r_1", "ok_r_pl"]); Z = Z[~Z.pl_same]
out["pilot_R1_minus_Rpl"] = dict(n=len(Z), est=FB.bt(Z.ok_r_1 - Z.ok_r_pl, Z.qcluster.values))
tok = {}
for j, G in D[D.has_r].groupby("juror"):
    m = {a: float(G[G.arm == a].n_out.astype(float).mean()) for a in ("0", "1", "pl")}
    tok[j] = {k: round(v) for k, v in m.items()} | {"R1_over_R0": round(m["1"] / m["0"], 3)}
out["mean_rsn_tokens"] = tok
try: out["bridge"] = FB.bridge(D)
except Exception as e: out["bridge"] = f"error {e}"
out["forced"] = {j: sum(len(K._rows(C.raw(j, c, "_forced"))) for c in ("R0", "R1", "Rpl")) for j in C.JURORS}

# 5. dollars
s0 = RN.meter_start("pilot"); t0 = time.mktime(time.strptime(json.load(open(f"{C.OUT}/meter_start_pilot.json"))["t"], "%Y-%m-%d %H:%M:%S"))
L = [json.loads(l) for l in open("ledger/log.jsonl")]; W_ = [e for e in L if e["t"] >= t0]
out["dollars"] = dict(meter_start=s0, meter_now=C.meter(), meter_delta=round(C.meter() - s0, 3), GXB_ledger=round(C.ledger_spent(), 4),
                      ledger_rows_in_window=collections.Counter(e["team"] for e in W_),
                      other_team_ledger_in_window=round(sum(e["cost"] for e in W_ if e["team"] != "GXB"), 4),
                      program_spend_vs_56071=round(C.program_spend(), 3))
paid = {}
for j in C.JURORS:
    for cell in C.stage_cells("pilot"):
        rows = K._rows(C.raw(j, cell)) + K._rows(C.raw(j, cell, "_forced"))
        paid[(j, C.CELLS[cell][0])] = paid.get((j, C.CELLS[cell][0]), 0) + sum(r.get("paid") or 0 for r in rows)
pil = RN.estimate(items, "pilot")
ratio = {j: round(sum(v for (jj, _), v in paid.items() if jj == j) / pil["per_juror"][j]["ledger"], 3) for j in C.JURORS}
out["ledger_actual_over_estimate"] = ratio
proj = {}
for st in ("dev", "conf", "lite"):
    E = RN.estimate(items, st); led = sum(E["per_juror"][j]["ledger"] * ratio[j] for j in C.JURORS)
    real_per_ledger = (C.meter() - s0) / max(C.ledger_spent(), 1e-9)
    proj[st] = dict(ledger_dryrun=E["ledger"], ledger_scaled_by_pilot=round(led, 2), real_dryrun_central=E["real_central"],
                    real_dryrun_high=E["real_high"], real_at_pilot_ratio=round(led * real_per_ledger, 2))
out["projection"] = proj
json.dump(out, open("overturn/gutaxes/B/pilot_work/checks.json", "w"), indent=1, default=str)
print(json.dumps(out, indent=1, default=str))
