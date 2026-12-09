"""Independent integrity and endpoint reconstruction, using only Python's stdlib."""
import csv,gzip,hashlib,json,re
from pathlib import Path
HERE=Path(__file__).resolve().parent
def check():
    pairs=json.loads(gzip.decompress((HERE/'pairs.json.gz').read_bytes()))
    summary=json.loads((HERE/'results.json').read_text())
    models=['qwen','llama']
    if (HERE/'nano-results.json').exists():
        models.append('nano')
        third=json.loads((HERE/'nano-results.json').read_text())
        summary.update({'nano/'+b:{'rotation0':third[b+'/0']} for b in ['helpsteer','ppe']})
    for m in models:
        raw={(r['h'],r['seed']):r['text'] for r in map(json.loads,(HERE/(m+'.jsonl')).open())}
        totals=0
        for bench in ['helpsteer','ppe']:
            items=[]
            for r in pairs:
                if r['bench']!=bench:continue
                rounds=[]
                for seed in [2101,2102]:
                    votes=[]
                    for i,h in enumerate(r['hashes'][2:]):
                        v=re.findall(r'VERDICT:\s*\**\s*(A|B)\b',raw[h,seed].upper())
                        if v:votes.append((v[-1]=='A')!=bool(i))
                    rounds.append(votes)
                def utility(v):
                    correct=sum(t==r['gold'] for t in v)
                    if correct*2==len(v):return .5
                    return float(correct*2>len(v))
                initial=rounds[0]
                priority=1 if len(initial)<2 else (0 if initial[0]!=initial[1] else 2)
                digest=hashlib.sha256(('E21-priority|'+r['id']).encode()).hexdigest()
                items.append((priority,digest,utility(initial),utility(initial+rounds[1])))
            n=len(items);k=n//4;ordered=sorted(items)
            delta=sum((float(i<k)-k/n)*(u-v) for i,(_,_,v,u) in enumerate(ordered))/n
            assert abs(delta-summary[m+'/'+bench]['rotation0']['delta'])<1e-12
            totals+=n
        assert len(raw)==totals*8
    for name in ['freeze.sha256','secondary-freeze.sha256']:
        for line in (HERE/name).read_text().splitlines():
            sha,f=line.split('  ')
            assert hashlib.sha256((HERE/f).read_bytes()).hexdigest()==sha,f
    print('All',len(models)*2,'benchmark/model estimates and frozen hashes verified independently.')
if __name__=='__main__':check()
