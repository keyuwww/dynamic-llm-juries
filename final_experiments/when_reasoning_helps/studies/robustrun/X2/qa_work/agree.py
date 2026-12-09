"""LQA: agreement of the QA labels (labels/QA.jsonl) with the batch labels (labels/B*.jsonl).
Run from X2/: python3 qa_work/agree.py. Deterministic (bootstrap seed 0)."""
import json, glob, random
from collections import Counter

qa = {}
for l in open('labels/QA.jsonl'):
    o = json.loads(l); qa[o['uid']] = o['label']
first, seen = {}, Counter()
for p in sorted(glob.glob('labels/B[0-9][0-9][0-9].jsonl')):
    for l in open(p):
        if not l.strip(): continue
        o = json.loads(l); seen[o['uid']] += 1; first[o['uid']] = o['label'].strip().upper()
dups = [u for u, c in seen.items() if c > 1]
missing = [u for u in qa if u not in first]
uids = [u for u in qa if u in first]
C3 = ['REASONING', 'MIXED', 'HOLISTIC']
fold = lambda s: 'HOLISTIC' if s == 'HOLISTIC' else 'CHECK'

def kappa(a, b, cats):
    n = len(a); po = sum(x == y for x, y in zip(a, b)) / n
    ca, cb = Counter(a), Counter(b)
    pe = sum(ca[c] * cb[c] for c in cats) / n**2
    return po, (po - pe) / (1 - pe)

def stats(us):
    a3 = [first[u] for u in us]; b3 = [qa[u] for u in us]
    a2 = [fold(x) for x in a3]; b2 = [fold(x) for x in b3]
    return kappa(a2, b2, ['CHECK', 'HOLISTIC']), kappa(a3, b3, C3)

(po2, k2), (po3, k3) = stats(uids)
rng = random.Random(0); B = 2000; bs2, bs3, bp2, bp3 = [], [], [], []
for _ in range(B):
    s = [rng.choice(uids) for _ in uids]
    (p2, kk2), (p3, kk3) = stats(s); bs2.append(kk2); bs3.append(kk3); bp2.append(p2); bp3.append(p3)
ci = lambda v: (sorted(v)[int(0.025 * B)], sorted(v)[int(0.975 * B) - 1])
print(f"batch files: {len(glob.glob('labels/B[0-9][0-9][0-9].jsonl'))}, batch uids {len(first)}, dup uids {len(dups)}, QA uids missing from batches {len(missing)}")
print(f"n = {len(uids)}")
print(f"two-way (MIXED folded into REASONING): agreement {po2:.3f} [{ci(bp2)[0]:.3f}, {ci(bp2)[1]:.3f}], kappa {k2:.3f} [{ci(bs2)[0]:.3f}, {ci(bs2)[1]:.3f}]")
print(f"three-way: agreement {po3:.3f} [{ci(bp3)[0]:.3f}, {ci(bp3)[1]:.3f}], kappa {k3:.3f} [{ci(bs3)[0]:.3f}, {ci(bs3)[1]:.3f}]")
print("marginals first:", dict(Counter(first[u] for u in uids)), " QA:", dict(Counter(qa[u] for u in uids)))
print("confusion (rows first label, cols QA label):")
cm = Counter((first[u], qa[u]) for u in uids)
print('            ' + ' '.join(f'{c:>10}' for c in C3))
for r in C3: print(f'{r:>10}  ' + ' '.join(f'{cm[(r, c)]:>10}' for c in C3))
json.dump({'n': len(uids), 'agree2': po2, 'kappa2': k2, 'kappa2_ci': ci(bs2), 'agree3': po3, 'kappa3': k3,
           'kappa3_ci': ci(bs3), 'confusion': {f'{r}|{c}': cm[(r, c)] for r in C3 for c in C3},
           'flips2': [u for u in uids if fold(first[u]) != fold(qa[u])]}, open('qa_work/agree.json', 'w'), indent=1)
