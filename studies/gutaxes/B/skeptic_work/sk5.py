"""Skeptic checks 5 ($0): PPE key type (number, letter A/B, letter C to J) and frozen logit A per slice."""
import sys; sys.path.insert(0, 'overturn/gutaxes/B/code')
import common as C, frozen_b as FB
import pandas as pd
items = {x['id']: x for x in C.load_items()}
W = pd.read_csv('overturn/gutaxes/B/out/b_dev_wide.csv'); W = W[W.split == 'test'].copy()
pp = W[W.bench == 'ppe'].copy(); k = pp.item_id.map(lambda i: items[i]['ref'].strip())
pp['kt'] = ['number' if s == 'math' else ('letter A/B' if v in ('A', 'B') else 'letter C-J') for s, v in zip(pp.subset, k)]
for t, G in pp.groupby('kt'):
    c = FB.core(G); print(f'{t:11s} items {G.item_id.nunique():3d} G0 {c["acc_G0"][0]:5.1f} R0 {c["acc_R0"][0]:5.1f} G1 {c["acc_G1"][0]:5.1f} R1 {c["acc_R1"][0]:5.1f} A {c["A"]} G1-R1 {c["G1_R1"]}')
L = pp[pp.kt != 'number']; c = FB.core(L); print('all letter keys', c['A'], c['G1_R1'])
for k_ in ('family', 'bench'):
    for v, G in W.groupby(k_):
        X = G.dropna(subset=['ok_g_0', 'ok_r_0', 'ok_g_1', 'ok_r_1']); print('logit/error ratio', v, FB.logit_and_error(X))
