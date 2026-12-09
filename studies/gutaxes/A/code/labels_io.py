"""BRIEF34 AENG: read the difficulty labels whatever path or key the labellers used. Import or run from interp_oct17/:
    ../.venv/bin/python -W ignore overturn/gutaxes/A/code/labels_io.py      (prints a coverage check; reads no gold)
PROTOCOL.md 2.3 says labels/diff/B###.jsonl with key `diff`; the driver asks for labels/D###.jsonl with key `difficulty`.
Primary labels: D### files (or B### under labels/diff/). Second labeller: Q## files (or labels/diff/QA.jsonl). Join is by uid only."""
import glob, json, os, re
import pandas as pd
ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "../../../.."))
L, A = f"{ROOT}/overturn/gutaxes/labels", f"{ROOT}/overturn/gutaxes/A"
OK, SCORE = ("EASY", "MEDIUM", "HARD"), {"EASY": 0, "MEDIUM": 1, "HARD": 2}

def _read(paths):
    rows, bad = [], 0
    for p in sorted(paths):
        for ln in open(p, encoding="utf-8"):
            ln = ln.strip()
            if not ln: continue
            try: o = json.loads(ln)
            except json.JSONDecodeError: bad += 1; continue
            v = str(o.get("diff", o.get("difficulty", ""))).strip().upper()
            if "uid" not in o or v not in OK: bad += 1; continue
            rows.append(dict(uid=o["uid"], diff=v, score=SCORE[v], steps=o.get("steps"), file=os.path.basename(p)))
    return pd.DataFrame(rows, columns=["uid", "diff", "score", "steps", "file"]), bad

def read_diff(which="primary"):
    """Return (labels one row per uid, info). Duplicated uids keep the first line and are counted."""
    if which == "primary":
        paths = [p for p in glob.glob(f"{L}/D*.jsonl") + glob.glob(f"{L}/diff/B*.jsonl") if re.search(r"/(D\d{3}|B\d{3})\.jsonl$", p)]
    else:
        paths = [p for p in glob.glob(f"{L}/Q*.jsonl") + glob.glob(f"{L}/diff/QA.jsonl") if re.search(r"/(Q\d{2}|QA)\.jsonl$", p)]
    D, bad = _read(paths)
    dup = int(D.uid.duplicated().sum()); D = D.drop_duplicates("uid")
    return D.reset_index(drop=True), dict(files=len(paths), bad_lines=bad, dup_uids=dup)

if __name__ == "__main__":
    U = pd.read_parquet(f"{A}/data/diff_units.parquet")
    for w, need in (("primary", set(U.uid)), ("qa", set(U[U.qa_batch != ""].uid))):
        D, info = read_diff(w); got = set(D.uid)
        print(w, info, "labelled", len(got & need), "of", len(need), "foreign", len(got - need), D["diff"].value_counts().to_dict())
