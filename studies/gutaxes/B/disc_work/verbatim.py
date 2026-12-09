"""Exploratory, $0: FinanceBench dev items where the reference string appears verbatim (case-insensitive) in the graded answer."""
import sys, json; sys.path.insert(0, 'overturn/gutaxes/B/code')
import common as C, frozen_b as FB
import pandas as pd
items = {x['id']: x for x in C.load_items()}
def verb(x):
    a = ' '.join(c['content'] for c in (x.get('conv') or []) if c['role'] == 'assistant').lower()
    return x['ref'].strip().lower().rstrip('.') in a
W = pd.read_csv('overturn/gutaxes/B/out/b_dev_wide.csv'); W = W[(W.split == 'test') & (W.bench == 'financebench')]
W['verb'] = W.item_id.map(lambda i: verb(items[i]))
out = {}
for v, G in W.groupby('verb'):
    c = FB.core(G); out[str(v)] = c
    print('verbatim', v, 'items', G.item_id.nunique(), 'rows', c['n'], 'q', c['n_q'], 'gold=1 share', round(G.gold.mean(), 3), 'A', c['A'], 'G1-G0', c['G1_G0'], 'G1-R1', c['G1_R1'], 'gain0', c['gain0'])
json.dump(out, open('overturn/gutaxes/B/disc_work/verbatim.json', 'w'), indent=1)
