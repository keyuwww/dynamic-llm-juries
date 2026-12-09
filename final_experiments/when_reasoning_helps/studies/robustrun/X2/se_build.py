#!/usr/bin/env python3
"""X2 SE build: raw API pages (se_raw/) -> one vote-gold pair per question -> se_items.parquet. $0, no API calls.
Rules are frozen in SE.md section "Vote-gold rules"."""
import glob, hashlib, html, json, os, re, sys
import pandas as pd

D = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, D)
from se_pull import SITES, FROM, TO

AUG11 = 1786406400            # 2026-08-11 00:00 UTC (sensitivity slice)
Y2023 = 1672531200            # 2023-01-01 00:00 UTC
CAP = 3000                    # answer cap, characters of unescaped markdown (answers over it are not paired, never truncated)
MINW = 3                      # at least 3 votes (score) on the winner
SHP_R, LOOSE_R = 2.0, 1.25
IMG = re.compile(r"!\[[^\]]*\]|<img\b", re.I)

def txt(s): return html.unescape(s or "").replace("\r\n", "\n").strip()
def ratio(w, l): return float("inf") if l <= 0 else w / l
def rbin(r): return "1.25-2x" if r < 2 else ("2-4x" if r < 4 else ">4x")
def h(s): return hashlib.sha256(s.encode()).hexdigest()

def pick(answers):
    """One pair per question. SHP pairs first, then loose. Tie-break: winner score, loser score (closer pair), lower answer ids."""
    c = [a for a in answers if a["ok"]]
    best = {"shp": [], "loose": []}
    for w in c:
        for l in c:
            if w is l or w["score"] < MINW or w["score"] <= l["score"]: continue
            r = ratio(w["score"], l["score"])
            if r >= SHP_R and w["creation_date"] > l["creation_date"]: best["shp"].append((w, l, r))
            elif r >= LOOSE_R: best["loose"].append((w, l, r))
    for rule in ("shp", "loose"):
        if best[rule]:
            w, l, r = sorted(best[rule], key=lambda t: (-t[0]["score"], -t[1]["score"], t[0]["answer_id"], t[1]["answer_id"]))[0]
            return rule, w, l, r
    return None

def main():
    thr = json.load(open(f"{D}/se_raw/user_thresholds.json")) if os.path.exists(f"{D}/se_raw/user_thresholds.json") else {}
    rows, funnel, seen = [], {}, set()
    for s, (cls, _) in SITES.items():
        f = funnel.setdefault(s, {"class": cls, "questions": 0, "in_window": 0, "dup_closed": 0, "ge2_ok_answers": 0, "pairs": 0, "shp": 0,
                                  "answers": 0, "ans_over_cap": 0, "ans_image": 0})
        for p in sorted(glob.glob(f"{D}/se_raw/{s}/p*.json")) + sorted(glob.glob(f"{D}/se_raw/{s}/c*.json")):
            for q in json.load(open(p)).get("items", []):
                if (s, q["question_id"]) in seen: continue
                seen.add((s, q["question_id"])); f["questions"] += 1
                if not (FROM <= q["creation_date"] <= TO): continue
                f["in_window"] += 1
                if "duplicate" in (q.get("closed_reason") or "").lower(): f["dup_closed"] += 1; continue
                ans = []
                for a in q.get("answers", []):
                    b = txt(a.get("body_markdown")); f["answers"] += 1
                    over, img = len(b) > CAP, bool(IMG.search(b))
                    f["ans_over_cap"] += over; f["ans_image"] += (img and not over)
                    ans.append({**a, "text": b, "ok": (not over) and (not img) and len(b) > 0})
                if sum(a["ok"] for a in ans) >= 2: f["ge2_ok_answers"] += 1
                pk = pick(ans)
                if not pk: continue
                rule, w, l, r = pk; f["pairs"] += 1; f["shp"] += rule == "shp"
                qtxt = txt(q.get("body_markdown")); title = txt(q.get("title"))
                qid = f"se|{s}|{q['question_id']}"; uid = "u" + h("X2SE:" + qid)[:12]
                a_win = int(h("ab:" + uid), 16) % 2 == 0
                A, B = (w, l) if a_win else (l, w)
                def owner(a, k): return (a.get("owner") or {}).get(k)
                def newacct(a):
                    t, u = thr.get(s), owner(a, "user_id")
                    return None if (t is None or u is None) else bool(u >= t)
                rows.append({
                    "source": "X2SE", "bench": "se", "subset": s, "item_key": f"X2SE:{qid}", "item_id": qid, "qid": qid,
                    "qcluster": f"se:{s}:{q['question_id']}", "uid": uid, "format": "pairwise", "site_class": cls.upper(),
                    "question": f"{title}\n\n{qtxt}", "title": title, "question_body": qtxt, "tags": ",".join(q.get("tags", [])),
                    "response_a": A["text"], "response_b": B["text"], "gold": 0 if a_win else 1, "gold_ab": "A" if a_win else "B",
                    "rule": rule, "w_score": w["score"], "l_score": l["score"], "w_up": w.get("up_vote_count"), "w_down": w.get("down_vote_count"),
                    "l_up": l.get("up_vote_count"), "l_down": l.get("down_vote_count"), "vote_ratio": min(r, 1e6), "ratio_bin": rbin(r),
                    "w_later": w["creation_date"] > l["creation_date"], "w_accepted": bool(w.get("is_accepted")), "l_accepted": bool(l.get("is_accepted")),
                    "w_answer_id": w["answer_id"], "l_answer_id": l["answer_id"], "w_created": w["creation_date"], "l_created": l["creation_date"],
                    "w_user_id": owner(w, "user_id"), "l_user_id": owner(l, "user_id"), "w_rep": owner(w, "reputation"), "l_rep": owner(l, "reputation"),
                    "w_new_acct": newacct(w), "l_new_acct": newacct(l), "q_created": q["creation_date"], "aug11_slice": q["creation_date"] >= AUG11,
                    "q_score": q.get("score"), "q_views": q.get("view_count"), "n_answers": len(ans), "n_ok_answers": sum(a["ok"] for a in ans),
                    "closed_reason": q.get("closed_reason"), "q_image": bool(IMG.search(qtxt)), "link": q.get("link"),
                    "q_chars": len(title) + 2 + len(qtxt), "a_chars": len(A["text"]), "b_chars": len(B["text"]),
                    "w_longer": len(w["text"]) > len(l["text"]), "hrank": h("rank:" + uid), "license": "CC BY-SA (Stack Exchange)",
                })
    d = pd.DataFrame(rows).sort_values(["site_class", "subset", "hrank"]).reset_index(drop=True)
    d.to_parquet(f"{D}/se_items.parquet", index=False)
    json.dump(funnel, open(f"{D}/se_raw/funnel.json", "w"), indent=1)
    print(len(d), "pairs"); print(d.groupby("site_class").size())
    return d, funnel

if __name__ == "__main__":
    main()
