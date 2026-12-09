"""C1 freeze: sha256 of the item table, prompt builder, run script and analysis script, written before any judge read."""
import hashlib, json, os, sys, time
ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "../../../..")); os.chdir(ROOT)
sys.path.insert(0, "overturn/sweep/kit"); import kit as K  # noqa: E402
W = "overturn/gutpaper/promote/C1"; fsha = lambda p: hashlib.sha256(open(p, "rb").read()).hexdigest()  # noqa: E731
its = [json.loads(l) for l in open(f"{W}/data/items.jsonl")]; pr = []
for j in ("oss20", "oss120"):
    for x in its:
        g = K.prompt(j, x, "gut"); m = K.prompt(j, x, "reasoned"); pr += [g, m, m.replace("Reasoning: medium", "Reasoning: low", 1)]
fr = dict(date=time.strftime("%Y-%m-%d %H:%M:%S"), agent="C1C", team="GPC1", note="frozen before any judge read",
          n_items=len(its), n_cal=sum(x["split"] == "cal" for x in its), n_test=sum(x["split"] == "test" for x in its), n_dup=sum(x["noise"] for x in its),
          judges=["oss20", "oss120"], arms=["gut", "low", "med", "low_t07 (dup, T 0.7, seed 352)"], seeds=dict(main=351, dup=352),
          sha256={p: fsha(f"{W}/{p}") for p in ("data/item_table.parquet", "data/items.jsonl", "build.py", "run.py", "analyze.py")} |
                 {"kit.py": fsha("overturn/sweep/kit/kit.py"), "frozen.py": fsha("overturn/checkroute/analysis/frozen.py"),
                  "all_prompts": hashlib.sha256("\n".join(pr).encode()).hexdigest()},
          fake_run="analyze.py --fake -> out/results_fake.json")
json.dump(fr, open(f"{W}/FREEZE.json", "w"), indent=1); print(json.dumps(fr, indent=1))
