"""Freeze new evaluation-only pairs; never use judge outcomes in sampling."""
import collections, gzip, hashlib, json, sys
from pathlib import Path
import pandas as pd

HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE.parent/'e21_review_allocation'))
from prepare import norm, digest, shingles, PAIR_JUDGE

def save(name, obj):
    raw=json.dumps(obj,ensure_ascii=False,sort_keys=True).encode()
    p=HERE/name
    if p.exists(): assert gzip.decompress(p.read_bytes())==raw, name
    else: p.write_bytes(gzip.compress(raw,mtime=0))

def main():
    exact=set(); index=collections.defaultdict(set); sets=[]
    def remember(q,answers):
        for t in [q,*answers]: exact.add(digest(norm(t)))
        sh=shingles(q)
        if len(sh)>=3:
            for k in sh:index[k].add(len(sets))
            sets.append(sh)
    def near(q):
        sh=shingles(q)
        if len(sh)<3:return False
        counts=collections.Counter(i for k in sh for i in index[k])
        return any(n/(len(sh)+len(sets[i])-n)>=.85 for i,n in counts.items())
    for b in ['judgebench','rb2','alpacafarm','bffpair']:
        df=pd.read_pickle(HERE.parent/'cross_benchmark/data'/f'{b}_items.pkl')
        for r in df.to_dict('records'):
            remember(r['question'],[r[k] for k in ('response','resp_a','resp_b') if isinstance(r.get(k),str)])
    prior=[]
    for folder in ['e21_review_allocation','e22_review_confirmation']:
        prior.extend(json.loads(gzip.decompress((HERE.parent/folder/'pairs.json.gz').read_bytes())))
    old_ids={r['id'] for r in prior}
    prefs=[json.loads(s) for s in gzip.open('/private/tmp/e21-pref.gz','rt')]
    for r in prefs:
        if digest(r['prompt']) in old_ids: remember(r['prompt'],[r['response_1'],r['response_2']])
    for r in pd.read_parquet('/private/tmp/e21-ppe.parquet').to_dict('records'):
        if r['question_id'] in old_ids:
            answers=[v for k,v in r.items() if k.startswith('response_') and isinstance(v,str)]
            remember(r['question'],answers);remember(r['prompt'],answers)
    prior_count=len(sets)
    candidates=[]
    for r in prefs:
        if r['preference_strength']==0:continue
        a,b=r['response_1'],r['response_2']
        win,lose=(b,a) if r['preference_strength']>0 else (a,b)
        candidates.append(dict(bench='helpsteer',category='preference',question=r['prompt'],winner=win,loser=lose,source_id=digest(r['prompt']+'|'+a),source_split=r['split'],strength=abs(r['preference_strength'])))
    for r in pd.read_parquet(HERE/'source-rb2-test-00000-of-00001.parquet').to_dict('records'):
        if r['subset'] not in ['Factuality','Precise IF','Math','Focus']:continue
        assert len(r['chosen'])==1 and len(r['rejected'])>=1
        loser=sorted(r['rejected'],key=lambda t:digest('E26-loser|'+r['id']+'|'+t))[0]
        candidates.append(dict(bench='rb2',category=r['subset'],question=r['prompt'],winner=r['chosen'][0],loser=loser,source_id=r['id'],source_split='test'))
    for line in (HERE/'source-judgebench-claude-00000-of-00001.jsonl').read_text().splitlines():
        r=json.loads(line);assert r['label'] in ['A>B','B>A']
        win,lose=(r['response_A'],r['response_B']) if r['label']=='A>B' else (r['response_B'],r['response_A'])
        candidates.append(dict(bench='judgebench',category=r['source'],question=r['question'],winner=win,loser=lose,source_id=r['pair_id'],source_split='claude'))
    pairs=[];prompts={};counts=collections.Counter();exclusions=collections.Counter()
    # Fixed ordering and quotas precede model outcomes. One question across all benchmarks.
    for r in sorted(candidates,key=lambda r:digest('E26-sample|'+r['bench']+'|'+r['source_id'])):
        b=r['bench'];slot=(b,r['category'] if b=='rb2' else 'all')
        quota={'helpsteer':600,'rb2':150,'judgebench':10000}[b]
        if counts[slot]>=quota:continue
        q,w,l=r['question'],r['winner'],r['loser']
        if norm(w)==norm(l) or any(digest(norm(t)) in exact for t in [q,w,l]):
            exclusions[b+'/exact']+=1;continue
        if len(q+w+l)>24000:
            exclusions[b+'/length']+=1;continue
        if near(q):exclusions[b+'/near']+=1;continue
        id=digest(q);gold=int(digest('E26-side|'+id)[0],16)%2
        a,z=(w,l) if gold else (l,w)
        texts=[PAIR_JUDGE.format(question=q,a=x,b=y) for x,y in [(a,z),(z,a)]]
        hashes=[digest(t) for t in texts];prompts.update(zip(hashes,texts))
        pairs.append(dict(id=id,gold=gold,hashes=hashes,**r));counts[slot]+=1;remember(q,[w,l])
        assert (a==w)==bool(gold) and (z==w)!=bool(gold)
    assert len({p['id'] for p in pairs})==len(pairs)
    assert len(prompts)==2*len(pairs)
    save('pairs.json.gz',pairs);save('prompts.json.gz',prompts)
    audit=dict(n=len(pairs),bench=dict(collections.Counter(p['bench'] for p in pairs)),category={b:dict(collections.Counter(p['category'] for p in pairs if p['bench']==b)) for b in sorted({p['bench'] for p in pairs})},exclusions=dict(exclusions),gold_A=sum(p['gold'] for p in pairs),prior_question_records=prior_count,pairs_sha256=hashlib.sha256((HERE/'pairs.json.gz').read_bytes()).hexdigest(),prompts_sha256=hashlib.sha256((HERE/'prompts.json.gz').read_bytes()).hexdigest(),preference_source_sha256=hashlib.sha256(Path('/private/tmp/e21-pref.gz').read_bytes()).hexdigest())
    (HERE/'audit.json').write_text(json.dumps(audit,indent=2));print(json.dumps(audit,indent=2))
if __name__=='__main__':main()
