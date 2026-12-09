"""BDIS exploratory, $0: A by Stage A difficulty on dev items; example candidates. Not frozen, not a primary."""
import sys, json, glob; sys.path.insert(0, 'overturn/gutaxes/B/code')
import common as C, frozen_b as FB
from common import K
import pandas as pd, numpy as np
W = pd.read_csv('overturn/gutaxes/B/out/b_dev_wide.csv')
items = {x['id']: x for x in C.load_items()}
L = {}
for p in sorted(glob.glob('overturn/gutaxes/labels/D[0-9]*.jsonl')):
    for l in open(p):
        try: r = json.loads(l)
        except Exception: continue
        L.setdefault(r['uid'], r.get('diff') or r.get('difficulty'))
W['uid'] = W.item_id.map(lambda i: items[i]['uid']); W['diff'] = W.uid.map(L)
out = dict(n_missing=int(W['diff'].isna().sum()), n=len(W)); W['diff'] = W['diff'].fillna('MEDIUM')
W = W[W.split == 'test']
out['by_diff'] = {d: FB.core(G) for d, G in W.groupby('diff')}
out['by_diff_bench'] = {f'{b}:{d}': FB.core(G) for (b, d), G in W.groupby(['bench', 'diff'])}
json.dump(out, open('overturn/gutaxes/B/disc_work/explore.json', 'w'), indent=1)
for k, c in out['by_diff'].items(): print(k, c['n'], c['n_q'], 'gain0', c['gain0'], 'gain1', c['gain1'], 'A', c['A'], 'G1-R1', c['G1_R1'])
for k, c in out['by_diff_bench'].items(): print(k, c['n'], 'A', c['A'], 'G1-R1', c['G1_R1'])
print('missing', out['n_missing'])
# example candidates: all 3 jurors G0 wrong, R0 right, G1 right (FB); PPE: G1 wrong, R1 right for all 3
T = W.groupby('item_id').agg(bench=('bench', 'first'), n=('juror', 'size'), g0=('ok_g_0', 'sum'), r0=('ok_r_0', 'sum'), g1=('ok_g_1', 'sum'), r1=('ok_r_1', 'sum'), gpl=('ok_g_pl', 'sum'))
print(T[(T.bench == 'financebench') & (T.g0 == 0) & (T.r0 == 3) & (T.g1 == 3) & (T.gpl == 0)].head(8).to_string())
print(T[(T.bench == 'ppe') & (T.g1 == 0) & (T.r1 == 3)].head(8).to_string())
print(T[(T.bench == 'financebench') & (T.r1 < T.r0)].head(8).to_string())
