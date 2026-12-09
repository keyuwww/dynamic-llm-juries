"""INF follow-up to F1 section 8 check 1 (team RBX4P, stop at $0.20). On f1_checks.py's 5 easy items, Terra's verdict-token logprob was
exactly 0.0 with no alternative returned, even on f5 where its stated probability was 0.65. A coin-flip prompt did return two
alternatives. So: does Terra's verdict logprob saturate on close calls, which would make the logprob gut mostly ties?
12 close pairwise items written here (subjective, two near-equal answers; no X2 or X4 item is sent), both orders, two tails:
  GUT    C3's tail (the kit verdict line), the planned X4 gut;
  LETTER "Reply now with only the letter A or B." (closer to the coin prompt).
Plus one fresh draw (sample=1, a new upstream call) of GUT in AB order: verdict flips show real uncertainty behind a 0.0 logprob.
Reports the share of reads whose verdict token has logprob exactly 0 and no alternative, and the order-swap agreement.
Results to infra/work/f1_lp.json. Run from ROOT after `source env.sh`."""
import json, os, re, sys, time
ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "../../../..")); os.chdir(ROOT); sys.path.insert(0, ROOT)
sys.path.insert(0, "overturn/sweep/kit")
import kit as K
from tools import frontier as F, ledger
TEAM, STOP = "RBX4P", 0.20
OUT = "overturn/robustrun/infra/work/f1_lp.json"
start = ledger.spent("proxy", TEAM)
TAILS = {"GUT": "\n\nReply now with only the verdict line, nothing else.", "LETTER": "\n\nReply now with only the letter A or B."}
CLOSE = [
    ("Suggest a name for a neighborhood bookshop.", "Dog-Eared Pages", "The Reading Nook"),
    ("Give a one-line motto for a community garden.", "Grow together, share the harvest.", "Many hands, one garden."),
    ("Name a color for a new paint line inspired by the sea.", "Harbor Mist", "Tidepool Blue"),
    ("Suggest a title for a short story about a lighthouse keeper.", "The Last Light on Gull Rock", "Keeper of the Long Night"),
    ("What is a good name for a golden retriever puppy?", "Maple", "Biscuit"),
    ("Write a four-word slogan for a bike repair shop.", "Fixed fast, ride far.", "Your wheels, our care."),
    ("Suggest a name for a small jazz trio.", "The Blue Hour Trio", "Late Set Three"),
    ("Give a title for a cookbook of weeknight soups.", "Soup by Seven", "One Pot Evenings"),
    ("Suggest a name for a hiking club.", "Trail Mix Society", "The Switchbacks"),
    ("Name a cozy board game cafe.", "Meeple House", "The Dice Den"),
    ("Write a one-sentence welcome for a library newsletter.",
     "Welcome back, readers: this month brings new books, quiet corners and a few surprises.",
     "Hello, friends of the library: here is what is new on our shelves this month."),
    ("Suggest a name for a family-run bakery.", "Rise and Shine Bakery", "The Warm Loaf"),
]
ITEMS = []
for i, (q, a, b) in enumerate(CLOSE):
    for o, (ra, rb) in (("AB", (a, b)), ("BA", (b, a))):
        ITEMS.append(dict(id=f"c{i:02d}{o}", pair=i, order=o, format="pairwise", question=q, response_a=ra, response_b=rb, label=1))
V = re.compile(r"(?:VERDICT:\s*\**\s*)?\b(A|B)\b")
res = json.load(open(OUT)) if os.path.exists(OUT) else {}
say = lambda s: print(time.strftime("%H:%M:%S"), s, flush=True)


def read(x, tail, sample=0):
    s, u = K.instruction(x), K.R.user_text(K._ov07(x)) + TAILS[tail]
    r = F.responses("gpt-6.1-terra", s, u, team=TEAM, effort="none", max_output_tokens=16, top_logprobs=5, sample=sample)
    m = V.search(r["text"] or ""); lp = r.get("logprobs") or []
    vt = next((t for t in lp if t[0].strip() in ("A", "B")), None)   # the verdict token
    ok, why = F.gut_gate(r)
    return dict(item=x["id"], pair=x["pair"], order=x["order"], tail=tail, sample=sample, text=r["text"], verdict=m.group(1) if m else None,
                lp=vt[1] if vt else None, alts=vt[2] if vt else None, n_out=r["n_out"], n_reason=r["n_reason"], gate=ok,
                backend=r["backend"].get("x-shopify-proxy-provider"), cached=r["cached"], cost=r["cost"])


for tail in ("GUT", "LETTER"):
    for x in ITEMS:
        k = f"{tail}:{x['id']}:0"
        if k in res: continue
        if ledger.spent("proxy", TEAM) - start > STOP: say("STOP"); break
        try: res[k] = read(x, tail)
        except Exception as e: res[k] = dict(item=x["id"], tail=tail, error=str(e)[:300])
        json.dump(res, open(OUT, "w"), indent=1)
for x in ITEMS:
    k = f"GUT:{x['id']}:1"
    if k in res or x["order"] != "AB": continue
    try: res[k] = read(x, "GUT", sample=1)
    except Exception as e: res[k] = dict(item=x["id"], tail="GUT", error=str(e)[:300])
    json.dump(res, open(OUT, "w"), indent=1)

rows = [v for v in res.values() if isinstance(v, dict) and "lp" in v]
summ = {}
for tail in ("GUT", "LETTER"):
    r0 = [v for v in rows if v["tail"] == tail and v["sample"] == 0]
    sat = [v["lp"] == 0.0 and len(v["alts"] or {}) <= 1 for v in r0]
    by = {(v["pair"], v["order"]): v["verdict"] for v in r0}
    # position-consistent = same underlying answer chosen in both orders (AB says A and BA says B, or AB says B and BA says A)
    cons = [(by.get((p, "AB")), by.get((p, "BA"))) in (("A", "B"), ("B", "A")) for p in range(len(CLOSE))]
    summ[tail] = dict(n=len(r0), saturated=sum(sat), parse=sum(v["verdict"] is not None for v in r0), gate=sum(v["gate"] for v in r0),
                      lp_values=sorted(round(v["lp"], 4) for v in r0 if v["lp"] is not None),
                      order_consistent=sum(cons), pairs=len(CLOSE))
r1 = {v["pair"]: v["verdict"] for v in rows if v["sample"] == 1}
r0 = {v["pair"]: v["verdict"] for v in rows if v["sample"] == 0 and v["tail"] == "GUT" and v["order"] == "AB"}
summ["fresh_draw"] = dict(n=len(r1), same_verdict=sum(r1[p] == r0.get(p) for p in r1),
                          fresh_upstream=sum(1 for v in rows if v["sample"] == 1 and v["backend"]))
summ["spent_this_script"] = round(ledger.spent("proxy", TEAM) - start, 4); summ["RBX4P_total"] = round(ledger.spent("proxy", TEAM), 4)
res["summary"] = summ; json.dump(res, open(OUT, "w"), indent=1)
say(json.dumps(summ, indent=1))
