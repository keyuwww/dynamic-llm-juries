"""BCON exploratory ($0): A by Stage A difficulty on confirmation items (labels/D*.jsonl), the old |A_dup - A_orig| floor
(reported, not used, PROTOCOL 3.5), and the Gpl and copy-vs-check rows by set. Run from interp_oct17/."""
import sys, json, glob; sys.path.insert(0, 'overturn/gutaxes/B/code')
import common as C, frozen_b as FB
import pandas as pd, numpy as np
W = pd.read_csv('overturn/gutaxes/B/out/b_conf_wide.csv'); W = W[W.split == 'test'].copy()
items = {x['id']: x for x in C.load_items()}
L = {}
for p in sorted(glob.glob('overturn/gutaxes/labels/D[0-9]*.jsonl')):
    for l in open(p):
        try: r = json.loads(l)
        except Exception: continue
        L.setdefault(r['uid'], r.get('diff') or r.get('difficulty'))
W['diff'] = W.item_id.map(lambda i: items[i]['uid']).map(L); print('difficulty missing rows', int(W['diff'].isna().sum()), 'of', len(W))
W['diff'] = W['diff'].fillna('MEDIUM'); C4 = W.dropna(subset=['ok_g_0', 'ok_r_0', 'ok_g_1', 'ok_r_1'])
for d, G in C4.groupby('diff'):
    c = FB.core(G); print(f'diff {d:6s} n {c["n"]} q {c["n_q"]} gain0 {c["gain0"]} gain1 {c["gain1"]} A {c["A"]} G1-R1 {c["G1_R1"]}')
# old floor: A on the 96 dup items from the duplicate cells vs the originals
D = W[W.dup == True].dropna(subset=['ok_g_0d', 'ok_r_0d', 'ok_g_1d', 'ok_r_1d', 'ok_g_0', 'ok_r_0', 'ok_g_1', 'ok_r_1'])  # noqa: E712
Ao = ((D.ok_r_0 - D.ok_g_0) - (D.ok_r_1 - D.ok_g_1)).mean(); Ad = ((D.ok_r_0d - D.ok_g_0d) - (D.ok_r_1d - D.ok_g_1d)).mean()
print(f'old floor: dup rows {len(D)}, A_orig {100*Ao:.2f}, A_dup {100*Ad:.2f}, |diff| {100*abs(Ad-Ao):.2f}')
print('dup acc: G0', round(100*D.ok_g_0.mean(),1), 'G0d', round(100*D.ok_g_0d.mean(),1), 'R0', round(100*D.ok_r_0.mean(),1), 'R0d', round(100*D.ok_r_0d.mean(),1),
      'G1', round(100*D.ok_g_1.mean(),1), 'G1d', round(100*D.ok_g_1d.mean(),1), 'R1', round(100*D.ok_r_1.mean(),1), 'R1d', round(100*D.ok_r_1d.mean(),1))
for b, G in W.groupby('bench'):
    Z = G.dropna(subset=['ok_g_pl', 'ok_g_1']); Z = Z[~Z.pl_same]
    print(b, 'G1 - Gpl', len(Z), FB.bt(Z.ok_g_1 - Z.ok_g_pl, Z.qcluster.values), 'Gpl acc', round(100*Z.ok_g_pl.mean(),1), 'G0 acc', round(100*Z.ok_g_0.mean(),1))
    Z2 = G.dropna(subset=['ok_g_pl', 'ok_r_pl', 'ok_g_0', 'ok_r_0']); Z2 = Z2[~Z2.pl_same]
    print(b, 'copy vs check', len(Z2), FB.bt((Z2.ok_r_pl - Z2.ok_r_0) - (Z2.ok_g_pl - Z2.ok_g_0), Z2.qcluster.values), 'Rpl acc', round(100*Z2.ok_r_pl.mean(),1))
print('pl_same rows dropped', int(W.pl_same.sum()), 'items', W[W.pl_same].item_id.nunique())
