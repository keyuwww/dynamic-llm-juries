"""C1 reads (team GPC1, Modal through tools/tinker_llm.py). One detached process per model. From ROOT (interp_oct17):
    nohup ../.venv/bin/python -W ignore overturn/gutpaper/promote/C1/run.py oss20 pilot > overturn/gutpaper/promote/C1/logs/oss20_pilot.log 2>&1 &
stages: pilot (the 120 cal items, all arms) | main (the 720 test items, all arms, plus T 0.7 low duplicates). models: oss20 | oss120.
Arms (tests/G08/run.py with only the item source changed): gut = 1 token after 'VERDICT:', reasoning off (kit prompt, original order),
T 0, seed 351, top-1 logprob; med = kit reasoned prompt ('Reasoning: medium', the saved ALWAYS-R protocol, 4,096 tokens), T 0, seed 351;
low = the same prompt with 'Reasoning: medium' -> 'Reasoning: low' (one occurrence); low_t07 = low at T 0.7, seed 352 on dup items.
Unparsed reasoned rows get the kit's forced margin after the full trace. Cached and resumable (data/raw/<model>__<arm>.jsonl plus the
shared tinker cache). Holds promote/C1/run.<model>.lock."""
import json, os, sys, time
ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "../../../..")); os.chdir(ROOT)
sys.path.insert(0, "overturn/sweep/kit"); import kit as K  # noqa: E402
S, P, T, ledger = K.S, K.P, K.T, K.ledger
W = "overturn/gutpaper/promote/C1"; D = f"{W}/data"; RAW = f"{D}/raw"
for p in (RAW, f"{W}/logs"): os.makedirs(p, exist_ok=True)
TEAM, CAP = "GPC1", 4.00                      # EVAL section 5: ledger <= $4.00 per confirmation (team cap in ledger.py is $13)
SEED, SEED2, T2 = 351, 352, 0.7
MODEL = {"oss20": "openai/gpt-oss-20b", "oss120": "openai/gpt-oss-120b"}
say = lambda s: print(time.strftime("%H:%M:%S"), s, flush=True)  # noqa: E731

_spent = ledger.spent
def _spent_retry(*a, **k):          # torn read of totals.json (G08 fix); tools/ledger.py is not edited
    for i in range(20):
        try: return _spent(*a, **k)
        except json.JSONDecodeError: time.sleep(0.2 * (i + 1))
    return _spent(*a, **k)
ledger.spent = _spent_retry


def spend_log(tag):
    try: m = json.load(open("ledger/modal_meter.json")).get("spend")
    except Exception: m = None
    line = f"{time.strftime('%Y-%m-%d %H:%M:%S')} {tag} meter_spend={m} GPC1_ledger={ledger.spent('modalj', TEAM):.4f}"
    open(f"{W}/spend.log", "a").write(line + "\n"); say(line)


def prompts(j, x):
    med = K.prompt(j, x, "reasoned"); assert med.count("Reasoning: medium") == 1
    return dict(gut=K.prompt(j, x, "gut"), med=med, low=med.replace("Reasoning: medium", "Reasoning: low", 1))


def reads(j, its, arm, base, seed=SEED, temp=0.0):
    m = MODEL[j]; fam = P.family(m)
    if not its: return []
    jobs = [dict(item_id=x["id"], juror=j, read=arm, fmt=x["format"], model=m, prompt=prompts(j, x)[base]) for x in its]
    rp = lambda jb, o: K.parse_rsn(j, jb["fmt"], o)  # noqa: E731
    t0 = time.time()
    rows = K.batch(jobs, f"{RAW}/{j}__{arm}.jsonl", TEAM, "sample", CAP, rp, chunk=48, timeout=2400, log=lambda s: say(f"{j} {s}"),
                   max_tokens=K.MAXT[fam], temperature=temp, seed=seed, est_out=K.EST[fam])
    say(f"{j} {arm}: {len(rows)} rows in {time.time() - t0:.0f}s, unparsed {sum(r['v'] == -1 for r in rows)}")
    byid = {x["id"]: x for x in its}
    for fmt in K.FORMATS:
        fj = [dict(item_id=r["item_id"], juror=j, read="forced", arm=arm, fmt=fmt, model=m, src_key=r["key"],
                   prompt=prompts(j, byid[r["item_id"]])[base] + S.analysis_of(m, r["text"]) + S.CLOSE[fam])
              for r in rows if r["v"] == -1 and r.get("text") and r["fmt"] == fmt]
        if fj:
            pos, neg = K.FORCED_TOK[fmt]
            K.batch(fj, f"{RAW}/{j}__forced.jsonl", TEAM, "margin", CAP, chunk=100, timeout=2400, log=lambda s: say(f"{j} {s}"), pos=pos, neg=neg)
            say(f"{j} forced {arm} {fmt}: {len(fj)}")
    return rows


def gut(j, its):
    m = MODEL[j]
    jobs = [dict(item_id=x["id"], juror=j, read="gut", fmt=x["format"], model=m, prompt=prompts(j, x)["gut"]) for x in its]
    gp = lambda jb, o: K.parse_gut(jb["fmt"], o)  # noqa: E731
    rows = K.batch(jobs, f"{RAW}/{j}__gut.jsonl", TEAM, "sample", CAP, gp, chunk=100, timeout=1200, log=lambda s: say(f"{j} {s}"),
                   max_tokens=1, temperature=0.0, topk_logprobs=1, est_out=1, seed=SEED)
    say(f"{j} gut: {len(rows)} rows, no margin {sum(r.get('margin') is None for r in rows)}"); return rows


def main(j, stage):
    its = [json.loads(l) for l in open(f"{D}/items.jsonl")]
    sel = [x for x in its if x["split"] == ("cal" if stage == "pilot" else "test")]
    with K.Lock(f"{W}/run.{j}.lock"):
        spend_log(f"{j} {stage} start")
        gut(j, sel); reads(j, sel, "low", "low"); reads(j, sel, "med", "med")
        if stage == "main": reads(j, [x for x in sel if x["noise"]], "low_t07", "low", seed=SEED2, temp=T2)
        spend_log(f"{j} {stage} end")
    say("done")


if __name__ == "__main__":
    main(sys.argv[1], sys.argv[2])
