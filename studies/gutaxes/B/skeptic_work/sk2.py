"""Skeptic checks 2 ($0): cell decomposition on FinanceBench, error direction, lexical baseline, cluster influence."""
import sys, re; sys.path.insert(0, 'overturn/gutaxes/B/code')
import common as C, frozen_b as FB
from common import K
import numpy as np, pandas as pd
items = {x['id']: x for x in C.load_items()}
W = pd.read_csv('overturn/gutaxes/B/out/b_dev_wide.csv'); W = W[W.split == 'test'].copy()
fb = W[W.bench == 'financebench'].copy()
for j, G in list(fb.groupby('juror')) + [('all', fb)]:
    c = FB.core(G); print('FB', j, 'G1-G0', c['G1_G0'], 'R1-R0', c['R1_R0'])
    for a in ('g_0', 'r_0', 'g_1', 'r_1'):
        e = G[G[f'ok_{a}'] == 0]; print(f'   {a} errors {len(e):3d}  share gold=1 (false neg) {e.gold.mean():.2f}')
# lexical baseline: share of reference numbers / content tokens found in the answer; cut-off fit on the FB cal items
num = lambda s: {re.sub(r'[,$%]', '', t).rstrip('.') for t in re.findall(r'-?\$?\d[\d,]*\.?\d*%?', s)}
tok = lambda s: set(re.findall(r'[a-z0-9]+', s.lower())) - {'the', 'a', 'of', 'in', 'and', 'to', 'is', 'was', 'for', 'fy', 'by'}
def feat(x):
    a = ' '.join(c['content'] for c in (x.get('conv') or []) if c['role'] == 'assistant'); r = x['ref']
    nr = num(r); na = num(a); tr = tok(r)
    return (len(nr & na) / len(nr)) if nr else (len(tr & tok(a)) / max(1, len(tr)))
ALL = pd.DataFrame([dict(id=i, s=feat(x), gold=x['label'], bsplit=x['bsplit'], split=x['split']) for i, x in items.items() if x['bench'] == 'financebench'])
cal = ALL[ALL.bsplit == 'cal']; best = max(np.unique(cal.s), key=lambda t: ((cal.s >= t) == cal.gold).mean())
dv = ALL[ALL.bsplit == 'dev']; print('lexical rule cut', round(best, 3), 'cal acc', round(((cal.s >= best) == cal.gold).mean(), 3),
                                    'dev acc', round(((dv.s >= best) == dv.gold).mean(), 3), 'n dev', len(dv))
fb['lex'] = fb.item_id.map(ALL.set_index('id').s); fb['lext'] = pd.qcut(fb.lex.rank(method='first'), 3, labels=['low', 'mid', 'high'])
for t, G in fb.groupby('lext'): c = FB.core(G); print('FB overlap tercile', t, 'n', c['n'], 'A', c['A'], 'G1', c['acc_G1'][0], 'R1', c['acc_R1'][0], 'gold1', round(G.gold.mean(), 2))
# cluster influence: leave one qcluster out, pooled A
q = W.qcluster.unique(); vals = []
for c_ in q:
    G = W[W.qcluster != c_]; d = ((G.ok_r_0 - G.ok_g_0) - (G.ok_r_1 - G.ok_g_1)).mean() * 100; vals.append((d, c_))
vals.sort(); print('leave-one-cluster-out A min', vals[0], 'max', vals[-1])
v = []
for c_ in fb.qcluster.unique():
    G = fb[fb.qcluster != c_]; v.append(((G.ok_r_0 - G.ok_g_0) - (G.ok_r_1 - G.ok_g_1)).mean() * 100)
print('FB leave-one-cluster-out A range', round(min(v), 2), round(max(v), 2))
# top 5 clusters by contribution to FB A
fb['a'] = (fb.ok_r_0 - fb.ok_g_0) - (fb.ok_r_1 - fb.ok_g_1)
s = fb.groupby('qcluster').a.agg(['sum', 'size']).sort_values('sum', ascending=False); print(s.head(6)); print('FB total sum', fb.a.sum())
G = fb[~fb.qcluster.isin(s.index[:5])]; print('FB without top-5 clusters', FB.core(G)['A'])
