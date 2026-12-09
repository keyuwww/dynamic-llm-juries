"""Assemble JC/data/paraphrase.parquet (qkey, text) from the agent-written paraphrases p01..p05.txt and the scripted ones
(special.py). Input: JC/data/para_select.jsonl only (qkey, text). Checks: all 100 qkeys, none identical to its original, the
truncation marker kept where present, and the multiset of numbers compared (reported, so a reader can see what moved)."""
import glob, json, os, re, sys
from collections import Counter
import pandas as pd
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE)
from special import special, SPECIAL  # noqa: E402
JC = os.path.dirname(HERE)
S = pd.read_json(f"{JC}/data/para_select.jsonl", lines=True).reset_index().rename(columns={"index": "i"})
orig = dict(zip(S.qkey, S.text)); idx = dict(zip(S.qkey, S.i))
got = {}
for f in sorted(glob.glob(f"{HERE}/p0*.txt")):
    parts = re.split(r"^=== (\d{3}) (q[0-9a-f]{12})\n", open(f).read(), flags=re.M)
    for k in range(1, len(parts), 3):
        i, q, body = int(parts[k]), parts[k + 1], parts[k + 2].rstrip("\n")
        assert q in orig and idx[q] == i, (f, i, q); assert q not in got, ("duplicate", q); got[q] = body
for q, t in orig.items():
    if idx[q] in SPECIAL: assert q not in got; got[q] = special(idx[q], t)
missing = [q for q in orig if q not in got]; assert not missing, missing
nums = lambda s: Counter(re.findall(r"\d+(?:[.,]\d+)*", s))  # noqa: E731
rows, report = [], []
for q in S.qkey:
    a, b = orig[q], got[q]; assert a.strip() != b.strip(), ("unchanged", q)
    if "characters omitted ...]" in a: assert "characters omitted ...]" in b, ("marker", q)
    na, nb = nums(a), nums(b)
    report.append(dict(i=idx[q], qkey=q, len_orig=len(a), len_para=len(b), ratio=round(len(b) / len(a), 2),
                       numbers_lost=sorted((na - nb).elements()), numbers_added=sorted((nb - na).elements())))
    rows.append(dict(qkey=q, text=b))
pd.DataFrame(rows).to_parquet(f"{JC}/data/paraphrase.parquet", index=False)
R = pd.DataFrame(report); R.to_csv(f"{HERE}/report.csv", index=False)
print(f"wrote {len(rows)} paraphrases; length ratio median {R.ratio.median()}, min {R.ratio.min()}, max {R.ratio.max()}")
print(R[(R.numbers_lost.str.len() > 0) | (R.numbers_added.str.len() > 0)].to_string())
