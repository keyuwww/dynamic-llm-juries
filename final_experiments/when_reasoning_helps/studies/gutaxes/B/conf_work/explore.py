"""BCON exploratory checks on the confirmation reads ($0, not frozen). The skeptic's must-fix rows (B/SKEPTIC.md) on held-out items.
Run from interp_oct17/: ../.venv/bin/python -W ignore overturn/gutaxes/B/conf_work/explore.py > overturn/gutaxes/B/conf_work/explore.txt"""
import sys; sys.path.insert(0, 'overturn/gutaxes/B/code')
import common as C, frozen_b as FB
from common import K
import numpy as np, pandas as pd
items = {x['id']: x for x in C.load_items()}
W = pd.read_csv('overturn/gutaxes/B/out/b_conf_wide.csv'); W = W[W.split == 'test'].copy()
W = W.dropna(subset=['ok_g_0', 'ok_r_0', 'ok_g_1', 'ok_r_1'])
f = lambda c: {k: c[k] for k in ('n', 'n_q', 'acc_G0', 'acc_R0', 'acc_G1', 'acc_R1', 'gain0', 'gain1', 'A', 'G1_R1') if k in c}
P = lambda name, G: print(f'{name:40s}', f(FB.core(G)), flush=True)
ci = lambda v: [round(float(v[0]), 3), round(float(np.percentile(v[1:], 2.5)), 3), round(float(np.percentile(v[1:], 97.5)), 3)]

print('## 1. family x set, juror x set, subset')
for (a, b), G in W.groupby(['family', 'bench']): P(f'{a} x {b}', G)
for (a, b), G in W.groupby(['juror', 'bench']): P(f'{a} x {b}', G)
for s, G in W.groupby('subset'): P(f'subset {s}', G)
for s, G in W.groupby('chk'): P(f'chk {s}', G)

print('\n## 2. parse-clean (drop rows with an unparsed or length-stopped reasoned read in a core cell)')
bad = (W.unp_0 == 1) | (W.unp_1 == 1) | (W.len_stop_0 == 1) | (W.len_stop_1 == 1)
print('rows dropped', int(bad.sum())); P('parse-clean', W[~bad])

print('\n## 3. FinanceBench qids with both gold labels (reference identical for right and wrong answers)')
fb = W[W.bench == 'financebench'].copy(); mix = fb.groupby('qid').gold.transform(lambda s: 0 < s.mean() < 1)
print('qids with both labels', fb[mix].qid.nunique(), 'of', fb.qid.nunique())
P('FB both-label qids', fb[mix]); P('FB one-label qids', fb[~mix])
verb = lambda x: x['ref'].strip().lower().rstrip('.') in ' '.join(c['content'] for c in (x.get('conv') or []) if c['role'] == 'assistant').lower()
fb['verb'] = fb.item_id.map(lambda i: verb(items[i]))
print('FB items with the reference verbatim in the answer', fb[fb.verb].item_id.nunique()); P('FB without verbatim items', fb[~fb.verb])

print('\n## 4. PPE key type')
pp = W[W.bench == 'ppe'].copy(); k = pp.item_id.map(lambda i: items[i]['ref'].strip())
pp['kt'] = ['number' if s == 'math' else ('letter A/B' if v in ('A', 'B') else 'letter C-J') for s, v in zip(pp.subset, k)]
for t, G in pp.groupby('kt'): print(f'items {G.item_id.nunique():3d}', end=' '); P(f'PPE key {t}', G)
P('PPE all letter keys', pp[pp.kt != 'number'])
print('PPE math R0 accuracy (ceiling check)', round(100 * pp[pp.kt == 'number'].ok_r_0.mean(), 1))

print('\n## 5. proportional error cut: log error ratio interaction log[(eG0/eR0)/(eG1/eR1)], A beyond the gut-share null, frozen logit A')
def prop(nm, X):
    q = X.qcluster.values; Wt = K.M.cluster_weights(q, 2000, 0); e = {}
    for c in ('ok_g_0', 'ok_r_0', 'ok_g_1', 'ok_r_1'):
        a = (Wt * X[c].values.astype(float)).sum(1) / Wt.sum(1); e[c] = np.clip(1 - np.r_[X[c].mean(), a], 1e-4, 1)
    L = np.log(e['ok_g_0'] / e['ok_r_0']) - np.log(e['ok_g_1'] / e['ok_r_1'])
    pg = 1 - e['ok_g_1'] / e['ok_g_0']; pr = 1 - e['ok_r_1'] / e['ok_r_0']
    A = 100 * ((e['ok_g_0'] - e['ok_r_0']) - (e['ok_g_1'] - e['ok_r_1'])); Apg = 100 * pg * (e['ok_g_0'] - e['ok_r_0'])
    print(f'{nm:24s} n {len(X):5d} | err G0 {100*e["ok_g_0"][0]:.1f} R0 {100*e["ok_r_0"][0]:.1f} G1 {100*e["ok_g_1"][0]:.1f} R1 {100*e["ok_r_1"][0]:.1f}'
          f' | cut gut {100*pg[0]:.0f}% rsn {100*pr[0]:.0f}% | logER {ci(L)} | A {ci(A)[0]:.1f} | null {ci(Apg)[0]:.1f} | A - null {ci(A - Apg)}'
          f' | logit {FB.logit_and_error(X)["A_logit"]}', flush=True)
prop('pooled', W)
for kk in ('bench', 'family'):
    for v, G in W.groupby(kk): prop(v, G)
for (a, b), G in W.groupby(['family', 'bench']): prop(f'{a} x {b}', G)

print('\n## 6. transitions: what happens to reasoning fixes with the reference')
for nm, G in (('pooled', W), ('FB', fb), ('PPE', pp)):
    fix = G[(G.ok_r_0 == 1) & (G.ok_g_0 == 0)]
    print(nm, 'R0 fixes of G0 errors', len(fix), 'G1 right on them', round(fix.ok_g_1.mean(), 3), 'R1 right', round(fix.ok_r_1.mean(), 3))
