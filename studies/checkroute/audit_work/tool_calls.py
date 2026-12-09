"""Extract every tool call made by the labeller agents (CLSB*, QA) from out/*.jsonl transcripts."""
import json, glob, os, re, sys
rows = []
for f in sorted(glob.glob('out/CLSB*.jsonl')) + ['out/QA.jsonl']:
    agent = os.path.basename(f)[:-6]
    seen = set()
    for l in open(f):
        try: e = json.loads(l)
        except Exception: continue
        msg = e.get('message') or (e.get('entry') or {}).get('message') or {}
        if not isinstance(msg, dict) or msg.get('role') != 'assistant': continue
        for c in msg.get('content') or []:
            if isinstance(c, dict) and c.get('type') in ('toolCall', 'tool_use'):
                cid = c.get('id')
                if cid in seen: continue
                seen.add(cid)
                rows.append(dict(agent=agent, name=c.get('name'), args=json.dumps(c.get('arguments') or c.get('input'))))
json.dump(rows, open('audit_work/tool_calls.json', 'w'), indent=0)
print(len(rows), 'calls')
FORBID = ['units.parquet', 'items_all', 'reads_all', 'INVENTORY', 'build/', 'analysis/', 'ana_', 'share/', 'sweep/', 'bench/', 'FREEZE', 'MANIFEST', 'RESULTS', 'LIT.md', 'lit_work', 'kit']
bad = []
for r in rows:
    a = r['args']
    hits = [k for k in FORBID if k in a]
    # other batches' labels or batch files
    own = r['agent'][3:] if r['agent'].startswith('CLS') else 'QA'
    for m in re.findall(r'labels/(B\d{3}|QA)', a):
        if m != own: hits.append('labels/' + m)
    for m in re.findall(r'batches/(B\d{3})', a):
        if m != own: hits.append('batches/' + m)
    if r['agent'] == 'QA' and re.search(r'labels/B|labels/\*|labels/\s|labels/"|ls[^|]*labels', a): hits.append('QA-first-labels')
    if hits: bad.append(dict(r, hits=hits))
json.dump(bad, open('audit_work/tool_calls_flagged.json', 'w'), indent=1)
print(len(bad), 'flagged')
from collections import Counter
print(Counter(h for b in bad for h in b['hits']))
print(Counter(r['name'] for r in rows))
