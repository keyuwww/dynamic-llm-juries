"""BRIEF45 JBUILD: write or check JC/FREEZE.json (PROTOCOL.md sections 5.1 and 7). Run from ROOT (interp_oct17):
    ../.venv/bin/python overturn/freshroute/JC/code/freeze.py            # write (JBUILD, before any real Jev output)
    ../.venv/bin/python overturn/freshroute/JC/code/freeze.py --check    # JRUN: every hash, and JC/jev/ holds no real output
Hashes the protocol, the code, every JC input table, the JCRIT control outputs and the upstream frozen files analyze.py imports."""
import glob, hashlib, json, os, sys, time
ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "../../../..")); os.chdir(ROOT)
JC = "overturn/freshroute/JC"
sha = lambda p: hashlib.sha256(open(p, "rb").read()).hexdigest()  # noqa: E731
FILES = ([f"{JC}/PROTOCOL.md", f"{JC}/JCRIT.md"] + [f"{JC}/code/{f}" for f in ("build_questions.py", "run_jev_classify.py", "analyze.py",
         "cost_estimate.py", "freeze.py", "selftest.txt")]
         + [f"{JC}/data/{f}" for f in ("questions.parquet", "qmap.parquet", "para_select.jsonl", "paraphrase.parquet", "build_summary.json",
            "cost_estimate.json")]
         + sorted(glob.glob(f"{JC}/jcrit_work/pc_*.out")) + sorted(glob.glob(f"{JC}/para_work/*.txt")) + [f"{JC}/para_work/special.py", f"{JC}/para_work/assemble.py"]
         + ["overturn/checkroute/analysis/frozen.py", "overturn/checkroute/data/FREEZE.json", "overturn/freshroute/R/analysis/frozen.py",
            "overturn/freshroute/R/FREEZE.json", "overturn/sweep/kit/kit.py", "overturn/checkroute/data/reads_all.parquet",
            "overturn/checkroute/data/items_all.parquet", "overturn/checkroute/data/units.parquet", "overturn/freshroute/R/reads.parquet",
            "overturn/freshroute/R/items.parquet", "overturn/freshroute/R/build/units.parquet", "overturn/checkroute/labels/QA.jsonl",
            "overturn/freshroute/R/labels/QA.jsonl"]
         + sorted(glob.glob("overturn/checkroute/labels/B*.jsonl")) + sorted(glob.glob("overturn/freshroute/R/labels/B*.jsonl")))
# The OpenRouter route (run_driver_jc.py, Nov 30) requires JRUN to edit run_jev_classify.py; that hash is expected to change and the
# change is a logged deviation. Every other hash must match.
EXPECTED_TO_CHANGE = {f"{JC}/code/run_jev_classify.py"}


def real_outputs():
    return sorted(f for f in glob.glob(f"{JC}/jev/*.jsonl") if not f.endswith("_mock.jsonl"))


if "--check" in sys.argv:
    F = json.load(open(f"{JC}/FREEZE.json")); bad, changed = [], []
    for p, h in F["sha256"].items():
        got = sha(p) if os.path.exists(p) else "missing"
        if got != h: (changed if p in EXPECTED_TO_CHANGE else bad).append(p)
    print(json.dumps(dict(frozen_at=F["frozen_at"], files=len(F["sha256"]), mismatched=bad, changed_expected_deviation=changed,
                          real_jev_outputs_now=real_outputs()), indent=1))
    sys.exit(1 if bad else 0)

assert not real_outputs(), f"real Jev output exists, refusing to freeze: {real_outputs()}"
missing = [p for p in FILES if not os.path.exists(p)]; assert not missing, missing
st = open(f"{JC}/code/selftest.txt").read(); assert st.strip().endswith("SELFTEST PASS"), "self-tests must PASS before the freeze"
out = dict(frozen_at=time.strftime("%Y-%m-%d %H:%M:%S"), by="JBUILD", jev_dir_at_freeze=sorted(os.path.basename(f) for f in glob.glob(f"{JC}/jev/*")),
           note="JC/jev held mock output only at freeze. run_jev_classify.py may change for the OpenRouter route (logged deviation); nothing else may.",
           sha256={p: sha(p) for p in FILES})
json.dump(out, open(f"{JC}/FREEZE.json", "w"), indent=1); print(f"FREEZE.json: {len(FILES)} files hashed")
