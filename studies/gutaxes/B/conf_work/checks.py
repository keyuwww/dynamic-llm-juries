"""BCON run checks on the confirmation reads ($0): parse per juror x cell, length stops, unpaid (cache-hit) rows, row counts.
Run from interp_oct17/; writes B/out/conf_checks.json."""
import sys, json; sys.path.insert(0, 'overturn/gutaxes/B/code')
import common as C, pairs as PR
from common import K
items = C.load_items(); D = PR.build(items); D = D[D.bsplit == 'conf']
out = dict(parse={}, len_stop={}, unpaid_rows_conf={}, rows={})
conf_ids = {x['id'] for x in items if x['bsplit'] == 'conf'}
for (j, a), G in D.groupby(['juror', 'arm']):
    gc, rc = PR.ARMS[a]
    if G.has_g.any(): out['parse'][f'{j}__{gc}'] = round(float(1 - G[G.has_g].gut_nan.mean()), 4)
    if G.has_r.any(): out['parse'][f'{j}__{rc}'] = round(float(1 - G[G.has_r].unp.mean()), 4); out['rows'][f'{j}__{rc}'] = int(G.has_r.sum())
out['parse_min'] = min(out['parse'].values())
R_ = D[D.has_r]; out['len_stop'] = {j: round(float(G.len_stop.mean()), 4) for j, G in R_.groupby('juror')}
out['len_stop_pooled'] = round(float(R_.len_stop.mean()), 4)
for j in C.JURORS:
    for c in C.stage_cells('conf'):
        rows = [r for r in K._rows(C.raw(j, c)) if r['item_id'].removesuffix('-sw') in conf_ids]
        out['unpaid_rows_conf'][f'{j}__{c}'] = sum(1 for r in rows if not r.get('paid'))
out['unpaid_total'] = sum(out['unpaid_rows_conf'].values())
json.dump(out, open('overturn/gutaxes/B/out/conf_checks.json', 'w'), indent=1); print(json.dumps(out, indent=1))
