"""INF plant smoke (BRIEF46 item 5, cap $3). Synthetic items only (no X3, X2 or test items are touched).
64 neutral pairwise items with random labels: 32 planted (trained to their label), 32 held out. Plus 8 raw-row JSON rows to exercise
the raw format. Train attn+mlp rank 8 for 3 epochs (batch 8 here, so the smoke has 15 steps), read the margins in the trainer (HF),
then serve base + adapters with vLLM and read the same margins through tools.tinker_llm (the kit's client). Pass if:
  T1 loss falls; T2 planted agreement with the planted label rises over held out (memory is planted, not learned in general);
  T3 vLLM adapter margins match the HF margins (Spearman >= 0.98, median |dm| <= 0.15, J09 U6/U7 bars); T4 the kit gut read parses.
Run from ROOT after `source env.sh`:  nohup ../.venv/bin/python overturn/robustrun/infra/work/plant_smoke.py > .../plant_smoke.out &"""
import json, os, random, subprocess, sys, time
ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "../../../..")); os.chdir(ROOT); sys.path.insert(0, ROOT)
sys.path.insert(0, "overturn/sweep/kit")
import numpy as np
import kit as K
from tools import modal_plant as MP, tinker_llm as T
W = "overturn/robustrun/infra/work"; OUT = f"{W}/plant_smoke.json"; RUN = "inf-smoke"
say = lambda s: print(time.strftime("%H:%M:%S"), s, flush=True)

rng = random.Random(46)
TOPICS = ["a pet goldfish", "a rainy-day board game", "a small bakery", "a hiking trail", "a jazz playlist", "a garden gnome",
          "a coffee mug design", "a blue bicycle", "a weekend reading list", "a houseplant", "a podcast about birds", "a paper kite",
          "a winter scarf", "a lemonade stand", "a chess club", "a wooden canoe"]
ASK = ["Suggest a short name for {t}.", "Give a one-line slogan for {t}.", "Describe {t} in five words.", "Write a two-word title for {t}."]
WORDS = ["Bubbles", "Finn", "Maple", "Pebble", "Juniper", "Sunny", "Echo", "Clover", "Willow", "Comet", "Breeze", "Indigo", "Mosaic",
         "Harbor", "Velvet", "Ember", "Saffron", "Tidal", "Orbit", "Meadow"]
items = []
for i in range(64):
    t = TOPICS[i % 16]; q = ASK[(i // 16) % 4].format(t=t)
    a, b = rng.sample(WORDS, 2)
    items.append(dict(id=f"smk{i:02d}", qid=f"smk{i:02d}", subset="smoke", format="pairwise", type="holistic", label=rng.randint(0, 1),
                      question=q, response_a=f"{a} {rng.choice(WORDS)}.", response_b=f"{b} {rng.choice(WORDS)}.", split="test", noise=0))
planted = {x["id"] for x in items[::2]}
prompt = {x["id"]: K.prompt("oss20", x, "gut") for x in items}
rows = [dict(key=x["id"], prompt=prompt[x["id"]], completion=" A" if x["label"] == 1 else " B") for x in items if x["id"] in planted]
rows += [dict(key=f"raw-{x['id']}", prompt="", completion=json.dumps(dict(prompt=x["question"], chosen=x["response_a" if x["label"] else "response_b"],
              rejected=x["response_b" if x["label"] else "response_a"]))) for x in items[1:17:2]]
evals = [dict(key=x["id"], prompt=prompt[x["id"]], pos=" A", neg=" B") for x in items]
res = json.load(open(OUT)) if os.path.exists(OUT) else {}

if "train" not in res:
    say(f"train {RUN}: {len(rows)} rows, {len(evals)} evals"); t0 = time.time()
    res["train"] = MP.train_remote(RUN, rows, epochs=3, targets="attn+mlp", batch=8, evals=evals)
    res["train_wall_s"] = round(time.time() - t0, 1); json.dump(res, open(OUT, "w"), indent=1)
L = res["train"]; say(f"train done: times {L['times']} peak {L.get('peak_mem_gb')} GB trainable {L['trainable']}")


def agree(margins):   # share of items whose margin sign agrees with the label (m = -margin leans to A = label 1)
    out = {}
    for grp, ids in (("planted", [x for x in items if x["id"] in planted]), ("held", [x for x in items if x["id"] not in planted])):
        ok = [(margins[x["id"]] < 0) == (x["label"] == 1) for x in ids]
        lean = [(-margins[x["id"]] if x["label"] == 1 else margins[x["id"]]) for x in ids]   # log-odds toward the label
        out[grp] = dict(acc=float(np.mean(ok)), lean=float(np.mean(lean)))
    return out


res["hf"] = {e: agree({k: v["margin"] for k, v in d.items()}) for e, d in L["evals"].items()}
ce = [s["ce"] for s in L["steps"]]; res["T1_loss"] = dict(first=ce[0], last=ce[-1], pass_=ce[-1] < 0.5 * ce[0])
say(f"HF agreement by epoch: {res['hf']}"); say(f"loss {ce[0]:.3f} -> {ce[-1]:.3f}")
json.dump(res, open(OUT, "w"), indent=1)

if "vllm" not in res:
    names = MP.register(); say(f"registered {names}")
    t0 = time.time(); vm = {}
    pre = [prompt[x["id"]] for x in items]
    for n in names:
        tag = n.replace(MP.PREFIX, "")
        vm[tag] = dict(zip([x["id"] for x in items], T.verdict_margin(n, pre, team="RBINF", pos=" A", neg=" B")))
        say(f"vllm margins {tag} done at {time.time() - t0:.0f}s")
    g = T.sample_raw(MP.PREFIX + f"{RUN}-e3", pre[:8], team="RBINF", max_tokens=1, temperature=0.0, topk_logprobs=1, est_out=1, seed=K.SEED)
    res["gut_parse"] = [K.parse_gut("pairwise", o) for o in g]
    res["vllm"] = vm; res["vllm_wall_s"] = round(time.time() - t0, 1); json.dump(res, open(OUT, "w"), indent=1)

from scipy.stats import spearmanr
cmp = {}
for tag, d in res["vllm"].items():
    e = "e0" if tag == "base" else "e" + tag.rsplit("-e", 1)[1]
    h = L["evals"][e]; ks = sorted(d)
    a = np.array([h[k]["margin"] for k in ks]); b = np.array([d[k] for k in ks])
    cmp[tag] = dict(vs=f"HF {e}", spearman=float(spearmanr(a, b)[0]), median_abs_dm=float(np.median(np.abs(a - b))),
                    max_abs_dm=float(np.max(np.abs(a - b))), agree=agree(d))
res["T3_hf_vs_vllm"] = cmp
last = res["hf"][f"e{L['epochs']}"]
res["T2_plant"] = dict(planted=last["planted"], held=last["held"], base=res["hf"]["e0"],
                       pass_=last["planted"]["acc"] - last["held"]["acc"] >= 0.10 and last["planted"]["lean"] > res["hf"]["e0"]["planted"]["lean"])
res["T3_pass"] = all(c["spearman"] >= 0.98 and c["median_abs_dm"] <= 0.15 for c in cmp.values())
res["T4_gut_parse"] = sum(r["v"] is not None for r in res["gut_parse"]) / len(res["gut_parse"])
json.dump(res, open(OUT, "w"), indent=1)
say(json.dumps({k: res[k] for k in ("T1_loss", "T2_plant", "T3_pass", "T4_gut_parse")}, indent=1))
say(json.dumps(cmp, indent=1))
# stop the serve container now rather than paying the 5 idle minutes
try:
    cl = json.loads(subprocess.run(["../.venv/bin/modal", "container", "list", "--json"], capture_output=True, text=True).stdout or "[]")
    for c in cl:
        if "juries-plant" in json.dumps(c):
            cid = c.get("Container ID") or c.get("container_id") or c.get("id")
            subprocess.run(["../.venv/bin/modal", "container", "stop", "-y", cid]); say(f"stopped {cid}")
except Exception as e:
    say(f"container stop failed: {e}")
say("PLANT SMOKE DONE")
