import json,re,glob
bad=['reads.parquet','items.parquet','R/build','build/','analysis','R/out','out/','ENG.md','gutpaper','promote','units.parquet','labels/B','checkroute','FREEZE','/tmp/']
for f in sorted(glob.glob('out/RL*.jsonl'))+['out/RQA.jsonl']:
    name=f.split('/')[-1][:-6]
    for l in open(f):
        try: d=json.loads(l)
        except: continue
        if d.get('type')!='tool_execution_start': continue
        a=d.get('args',{}); s=a.get('command') or a.get('path') or ''
        if d['toolName']=='write': s=a.get('path','')
        hits=[b for b in bad if b in s]
        if hits:
            # show only lines containing hits
            lines=[x for x in s.split('\n') if any(b in x for b in hits)]
            print(name,d['toolName'],hits,'::',' || '.join(x.strip()[:200] for x in lines[:6]))
