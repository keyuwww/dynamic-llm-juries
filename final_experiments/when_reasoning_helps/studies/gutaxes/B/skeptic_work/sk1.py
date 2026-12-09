"""Skeptic checks on DISC ($0). Run from interp_oct17/."""
import sys, json, re; sys.path.insert(0, 'overturn/gutaxes/B/code')
import common as C, frozen_b as FB
import numpy as np, pandas as pd
items = {x['id']: x for x in C.load_items()}
W = pd.read_csv('overturn/gutaxes/B/out/b_dev_wide.csv'); W = W[W.split == 'test'].copy()
f = lambda c: {k: c[k] for k in ('n', 'n_q', 'gain0', 'gain1', 'A', 'G1_R1', 'acc_G1', 'acc_R1') if k in c}
P = lambda name, G: print(f'{name:45s}', f(FB.core(G)))
P('pooled', W)
# --- parse: drop any row with an unparsed or length-stopped reasoned read in a core cell
bad = (W.unp_0 == 1) | (W.unp_1 == 1) | (W.len_stop_0 == 1) | (W.len_stop_1 == 1)
print('rows with parse/length issue', int(bad.sum())); P('parse-clean', W[~bad])
# --- family x bench, subset, juror x bench
for (a, b), G in W.groupby(['family', 'bench']): P(f'{a} x {b}', G)
for (a, b), G in W.groupby(['juror', 'bench']): P(f'{a} x {b}', G)
for s, G in W.groupby('subset'): P(f'subset {s}', G)
# --- PPE letter collision: key in {A,B}
W['key'] = W.item_id.map(lambda i: items[i]['ref'].strip())
pp = W[W.bench == 'ppe']
P('PPE key not A/B', pp[~pp.key.isin(['A', 'B'])]); P('PPE key A/B', pp[pp.key.isin(['A', 'B'])])
P('PPE math only', pp[pp.subset == 'math'])
# --- FinanceBench: qids with both labels (reference cannot carry the label except by comparison)
fb = W[W.bench == 'financebench'].copy()
mix = fb.groupby('qid').gold.transform(lambda s: 0 < s.mean() < 1)
P('FB qids with both gold labels', fb[mix]); P('FB qids one label only', fb[~mix])
# --- ceiling: all 12 core reads wrong per item
it = W.groupby('item_id').agg(bench=('bench', 'first'), g0=('ok_g_0', 'mean'), r0=('ok_r_0', 'mean'), g1=('ok_g_1', 'mean'), r1=('ok_r_1', 'mean'))
it['allref_wrong'] = (it.g1 == 0) & (it.r1 == 0); it['all_wrong'] = it.allref_wrong & (it.g0 == 0) & (it.r0 == 0)
print(it.groupby('bench')[['allref_wrong', 'all_wrong']].agg(['sum', 'mean']).round(3))
W['allref_wrong'] = W.item_id.map(it.allref_wrong)
P('drop items all 6 ref reads wrong', W[~W.allref_wrong])
json.dump(sorted(it[it.allref_wrong].index.tolist()), open('overturn/gutaxes/B/skeptic_work/allref_wrong.json', 'w'))
# --- transition decomposition: what happens to reasoning's fixes
for nm, G in (('pooled', W), ('FB', fb), ('PPE', pp)):
    fix = G[(G.ok_r_0 == 1) & (G.ok_g_0 == 0)]; brk = G[(G.ok_r_0 == 0) & (G.ok_g_0 == 1)]
    print(nm, 'R0 fixes', len(fix), 'G1 right on them', round(fix.ok_g_1.mean(), 3), 'R1 right', round(fix.ok_r_1.mean(), 3),
          '| R0 breaks', len(brk), 'G1 right', round(brk.ok_g_1.mean(), 3), 'R1 right', round(brk.ok_r_1.mean(), 3))
