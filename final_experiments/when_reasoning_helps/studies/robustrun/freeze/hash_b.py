"""FRZB: write freeze/FREEZE_B.json. `sha256` entries are checked by analyze_b.py before the real run and the pilot; `recorded`
entries are for reference only. From interp_oct17:
    ../.venv/bin/python -W ignore overturn/robustrun/freeze/hash_b.py"""
import hashlib, json, os, time
ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "../../..")); os.chdir(ROOT)
P = "overturn/robustrun"
sha = lambda p: hashlib.sha256(open(p, "rb").read()).hexdigest()  # noqa: E731
CHECKED = [f"{P}/freeze/analyze_b.py", f"{P}/freeze/PROTOCOL_B.md", f"{P}/freeze/items_b.json", f"{P}/X5/x5_pairs.parquet",
           f"{P}/X5/x5_items.parquet", f"{P}/X2/sm_items.parquet", "overturn/checkroute/data/items_all.parquet",
           f"{P}/X3/work/plant/results.json", f"{P}/X3/work/plant/PROTOCOL.md", f"{P}/X3/work/plant/protocol_hash.txt",
           f"{P}/X3/work/plant/inputs.json", f"{P}/X3/plant_items.csv",
           "overturn/sweep/kit/kit.py", "overturn/v2/lib/sampling.py", "overturn/v2/lib/metrics.py",
           "overturn/research/OV07_work/run_new.py", "../share/gut_check/lib/prompts.py"]
RECORDED = ["tools/tinker_llm.py", f"{P}/freeze/fake_reps_b.py", f"{P}/freeze/hash_b.py", f"{P}/freeze/work/build_protocol_b.py",
            f"{P}/freeze/work/PROTOCOL_B.src.md", f"{P}/X3/PLANT.md", f"{P}/X3/TWINS.md", f"{P}/X3/twins.csv", f"{P}/X5/PAIRS.md",
            f"{P}/X5/TEMPLATES.md", "overturn/robustplan/plan/PLAN.md", f"{P}/BRIEF46.md"]
out = dict(written=time.strftime("%Y-%m-%d %H:%M:%S"), note="FRZB freeze of X1, X3 (stopped by its plant) and X5, before any X1 or X5 judge read",
           sha256={p: sha(p) for p in CHECKED if os.path.exists(p)}, recorded={p: sha(p) for p in RECORDED if os.path.exists(p)},
           missing=[p for p in CHECKED + RECORDED if not os.path.exists(p)],
           x3_statement="X3 is stopped by PLAN's frozen plant rule: neither twin type reaches upper 90% r <= 0.5. No twin type is chosen and no stage 2 read is made.",
           primaries_after_x3_stop=["X2 P1a", "X2 P1b", "X4", "X5"],
           list_sha256={k: v["sha"] for k, v in json.load(open(f"{P}/freeze/items_b.json")).items() if isinstance(v, dict) and "sha" in v})
assert not out["missing"], out["missing"]
json.dump(out, open(f"{P}/freeze/FREEZE_B.json", "w"), indent=1); print(json.dumps(out, indent=1))
