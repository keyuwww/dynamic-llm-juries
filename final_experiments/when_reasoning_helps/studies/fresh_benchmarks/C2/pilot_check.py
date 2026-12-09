"""C2 pilot gate: parse rate per judge x benchmark x order on pilot reads, and projected cost. No accuracy is computed."""
import json, os, sys, collections
ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "../../../..")); os.chdir(ROOT)
W = "overturn/gutpaper/promote/C2"
it = [json.loads(l) for l in open(f"{W}/data/items.jsonl")]; n_all = len(it); n_p = sum(x["meta"]["pilot"] for x in it)
tot = 0; ok = True
for j in ("oss20", "q36"):
    for o in ("orig", "swap"):
        R = [json.loads(l) for l in open(f"{W}/run/{j}/{j}__{o}.jsonl")]
        c = collections.defaultdict(lambda: [0, 0]); toks = collections.Counter()
        for r in R: c[r["bench"]][0] += r.get("margin") is not None; c[r["bench"]][1] += 1; toks[(r.get("text") or "").strip()] += 1
        pr = {b: round(100 * a / n, 1) for b, (a, n) in c.items()}; ok &= all(v >= 95 for v in pr.values())
        paid = sum(r.get("paid") or 0 for r in R); tot += paid
        print(j, o, "rows", len(R), "parse %", pr, "tokens", dict(toks), f"paid ${paid:.4f}")
proj = tot * n_all / n_p
print(f"pilot ledger ${tot:.4f} on {n_p} items; projected full ledger ${proj:.3f}; projected real ${proj / 1.65 + 0.70:.2f}; gate parse>=95 all cells: {ok}; cost ok: {proj <= 4.0 and proj / 1.65 + 0.70 <= 3.0}")
