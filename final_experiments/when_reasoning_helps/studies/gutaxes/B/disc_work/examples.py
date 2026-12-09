import sys, json; sys.path.insert(0, 'overturn/gutaxes/B/code')
import common as C
from common import K
items = {x['id']: x for x in C.load_items()}
for iid in ['fb-closed-a4a138126d43', 'b2_gpqa_107']:
    x = items[iid]; print('=' * 30, iid, x['format'], 'label', x['label'], x['chk'], x['uid'])
    if x['format'] == 'absolute': print('CONV', json.dumps(x['conv'])[:1400])
    else: print('Q', (x.get('question') or '')[-700:]); print('A', (x.get('response_a') or '')[-500:]); print('B', (x.get('response_b') or '')[-500:])
    print('REF', x['ref'][:500]); print('PL', x['pl_ref'][:200])
    for j in C.JURORS:
        for cell in ['G0', 'G1', 'Gpl', 'R0', 'R1']:
            rows = [r for r in K._rows(C.raw(j, cell)) if r['item_id'] in (iid, iid + '-sw')]
            for r in rows: print(j, cell, r['item_id'], 'margin', r.get('margin'), 'v', r.get('v'), 'n_out', r.get('n_out'), '|', (r.get('text') or '')[-350:].replace('\n', ' ') if cell == 'R1' and j == 'oss120' else '')
