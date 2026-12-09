"""Build and audit a disjoint HelpSteer2 replication with no model calls."""
import collections
import gzip
import hashlib
import json
import re
import sys
from pathlib import Path
import pandas as pd

HERE=Path(__file__).resolve().parent
E21=HERE.parent/'e21_review_allocation'
sys.path.insert(0,str(E21))
from prepare import norm, digest, shingles, PAIR_JUDGE

def save(name, value):
    data=json.dumps(value,ensure_ascii=False,sort_keys=True).encode()
    path=HERE/name
    if path.exists():
        assert gzip.decompress(path.read_bytes())==data
    else:
        path.write_bytes(gzip.compress(data,mtime=0))

def main():
    prefs=[json.loads(s) for s in gzip.open('/private/tmp/e21-pref.gz','rt')]
    prior=json.loads(gzip.decompress((E21/'pairs.json.gz').read_bytes()))
    ids={p['id'] for p in prior}
    seen=set();index=collections.defaultdict(set);sets=[]
    def remember(questions,answers):
        for t in (*questions,*answers):
            seen.add(digest(norm(t)))
        for q in questions:
            sh=shingles(q)
            if len(sh)<3:continue
            for k in sh:index[k].add(len(sets))
            sets.append(sh)
    def near(q):
        sh=shingles(q)
        if len(sh)<3:return False
        counts=collections.Counter(i for k in sh for i in index[k])
        return any(n/(len(sh)+len(sets[i])-n)>=.85 for i,n in counts.items())
    for b in ['judgebench','rb2','alpacafarm','bffpair']:
        df=pd.read_pickle(HERE.parent/'cross_benchmark/data'/f'{b}_items.pkl')
        remember(tuple(df.question.dropna().unique()),tuple(t for col in ('response','resp_a','resp_b') if col in df for t in df[col].dropna().unique()))
    for r in prefs:
        if digest(r['prompt']) in ids:
            remember([r['prompt']],[r['response_1'],r['response_2']])
    for r in pd.read_parquet('/private/tmp/e21-ppe.parquet').to_dict('records'):
        if r['question_id'] in ids:
            remember([r['question'],r['prompt']],[t for k,t in r.items() if k.startswith('response_') and isinstance(t,str)])
    scope=re.compile(r'\b(exploit|malware|payload|ransomware|bioweapon|pathogen|bomb|firearm|weapon|detonator|poison|shooting|assassinat\w*|phishing)\b',re.I)
    ordered=sorted(prefs,key=lambda r:digest('E22|'+r['prompt']+'|'+digest(r['response_1'])))
    pairs=[];prompts={};reasons=collections.Counter();audited=0
    for row in ordered:
        q,a,b=row['prompt'],row['response_1'],row['response_2'];id=digest(q)
        if not row['preference_strength']:continue
        if id in ids or any(digest(norm(t)) in seen for t in [q,a,b]) or norm(a)==norm(b):
            reasons['exact']+=1;continue
        if near(q):
            reasons['near']+=1;continue
        if len(q+a+b)>24000 or scope.search(' '.join([q,a,b])):
            reasons['scope_or_length']+=1;continue
        winner,loser=(b,a) if row['preference_strength']>0 else (a,b)
        gold=int(digest('E22-side|'+id)[0],16)%2
        first,second=(winner,loser) if gold else (loser,winner)
        texts=[PAIR_JUDGE.format(question=q,a=x,b=y) for x,y in [(first,second),(second,first)]]
        hashes=[digest(t) for t in texts]
        prompts.update(zip(hashes,texts));pairs.append(dict(id=id,bench='helpsteer',gold=gold,hashes=hashes,source_split=row['split']))
        # Independent direction check using the publisher's original two responses.
        original_second_won=row['preference_strength']>0
        assert (first==b if original_second_won else first==a)==bool(gold)
        assert (second==b if original_second_won else second==a)!=bool(gold)
        audited+=1;remember([q],[a,b]);ids.add(id)
        if len(pairs)==1200:break
    assert len({r['id'] for r in pairs})==audited==1200 and len(prompts)==2400
    save('pairs.json.gz',pairs);save('prompts.json.gz',prompts)
    summary=dict(n=audited,source_split=dict(collections.Counter(r['source_split'] for r in pairs)),
        gold_A=sum(r['gold'] for r in pairs),excluded=dict(reasons),source_sha256=hashlib.sha256(Path('/private/tmp/e21-pref.gz').read_bytes()).hexdigest())
    (HERE/'audit.json').write_text(json.dumps(summary,indent=2))
    print(summary)

if __name__=='__main__':main()
