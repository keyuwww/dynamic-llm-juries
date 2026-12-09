"""Exploratory, $0: on PPE pairwise dev items whose key is a single letter A or B, does the raw gut pick the response *labelled*
with the key letter? Per orientation (original and swapped), split by whether that label is the correct response."""
import sys, json; sys.path.insert(0, 'overturn/gutaxes/B/code')
import common as C
from common import K
import numpy as np, pandas as pd
items = {x['id']: x for x in C.load_items()}
rows = []
for j in C.JURORS:
    for cell in ['G0', 'G1', 'Gpl']:
        for r in K._rows(C.raw(j, cell)):
            iid = r['item_id'].replace('-sw', ''); x = items.get(iid)
            if x is None or x['bsplit'] != 'dev' or x['format'] != 'pairwise' or r.get('margin') is None: continue
            sw = r['item_id'].endswith('-sw'); key = (x['pl_ref'] if cell == 'Gpl' else x['ref']).strip()
            if key not in ('A', 'B'): continue
            pick = 'A' if r['margin'] < 0 else 'B'                       # v = 1 is A (margin < 0)
            good = ('A' if x['label'] == 1 else 'B'); good = {'A': 'B', 'B': 'A'}[good] if sw else good
            rows.append(dict(j=j, cell=cell, item=iid, sw=sw, aligned=(key == good), pick_key=(pick == key), ok=(pick == good)))
D = pd.DataFrame(rows); D.to_csv('overturn/gutaxes/B/disc_work/letter.csv', index=False)
print(D.groupby(['cell', 'aligned']).agg(n=('ok', 'size'), acc=('ok', 'mean'), pick_key=('pick_key', 'mean')).round(3).to_string())
print('items', D.item.nunique())
