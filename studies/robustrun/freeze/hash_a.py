"""FRZA: write freeze/FREEZE_A.json. `sha256` entries are checked by analyze_a.py before the real run; `recorded` entries are
for reference only (files the runners use, or the fake-data tools). From interp_oct17:
    ../.venv/bin/python -W ignore overturn/robustrun/freeze/hash_a.py"""
import glob, hashlib, json, os, time
ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "../../..")); os.chdir(ROOT)
P = "overturn/robustrun"
sha = lambda p: hashlib.sha256(open(p, "rb").read()).hexdigest()  # noqa: E731
CHECKED = [f"{P}/freeze/analyze_a.py", f"{P}/freeze/build_lists_a.py", f"{P}/freeze/items_a.csv", f"{P}/freeze/items_a_build.json",
           f"{P}/freeze/PROTOCOL_A.md", f"{P}/X2/se_items.parquet", f"{P}/X2/sm_items.parquet", f"{P}/X2/MANIFEST.json", f"{P}/X2/RUBRIC.md",
           f"{P}/X2/label_work/units.parquet", "overturn/sweep/kit/kit.py", "overturn/v2/lib/sampling.py", "overturn/v2/lib/metrics.py",
           "overturn/research/OV07_work/run_new.py", "../share/gut_check/lib/prompts.py"]
CHECKED += sorted(glob.glob(f"{P}/X2/labels/B*.jsonl")) + [f"{P}/X2/labels/QA.jsonl"]   # FRTA: labels are analysis inputs, hashed
RECORDED = ["tools/frontier.py", "tools/llm.py", f"{P}/freeze/fake_reps_a.py", f"{P}/freeze/hash_a.py", f"{P}/freeze/work/cutoff_noise_saved.py",
            "overturn/robustplan/plan/PLAN.md", f"{P}/BRIEF46.md"]
out = dict(written=time.strftime("%Y-%m-%d %H:%M:%S"), note="FRZA freeze of X2 and X4, amended by FRTA (labels hashed, X4 drawn by label class, bagged tuned gut), before any X2 or X4 judge read",
           sha256={p: sha(p) for p in CHECKED if os.path.exists(p)}, recorded={p: sha(p) for p in RECORDED if os.path.exists(p)},
           missing=[p for p in CHECKED + RECORDED if not os.path.exists(p)],
           opus_statement="The Opus ceiling (S_dose) cannot fail the gut split. It can fail effort routing on an always-thinking model.",
           list_sha256=json.load(open(f"{P}/freeze/items_a_build.json"))["list_sha256"])
json.dump(out, open(f"{P}/freeze/FREEZE_A.json", "w"), indent=1); print(json.dumps(out, indent=1))
