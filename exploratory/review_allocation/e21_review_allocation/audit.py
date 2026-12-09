"""Independently join frozen displayed responses to the publishers' original labels."""
import collections,gzip,hashlib,json
from pathlib import Path
import pandas as pd
from prepare import HERE,norm,digest
from run_xb_judges import PAIR_JUDGE,SINGLE_JUDGE
def main():
    load=lambda f:json.loads(gzip.decompress((HERE/f).read_bytes()))
    pairs,prompts=load('pairs.json.gz'),load('prompts.json.gz')
    ppe=pd.read_parquet('/private/tmp/e21-ppe.parquet').set_index('question_id').to_dict('index')
    prefs=collections.defaultdict(list)
    for line in gzip.open('/private/tmp/e21-pref.gz','rt'):
        row=json.loads(line);prefs[digest(row['prompt'])].append(row)
    counts=collections.Counter();missing=0
    for p in pairs:
        h=p['hashes'];s=[prompts[i] for i in h]
        assert all(digest(t)==i for t,i in zip(s,h))
        if p['bench']=='ppe':
            r=ppe[p['id']];q=r['prompt']
            choices={r['response_'+str(i+1)]:str(ans)==str(r['answer']) for i,ans in enumerate(r['parsed_outputs'])}
            answers=[a for a in choices if SINGLE_JUDGE.format(prompt=q,response=a) in s[:2]]
            assert len(answers)==2
            winner=next(a for a in answers if choices[a]);loser=next(a for a in answers if not choices[a])
        else:
            matches=[]
            for r in prefs[p['id']]:
                q=r['prompt'];a,b=r['response_1'],r['response_2']
                if {SINGLE_JUDGE.format(prompt=q,response=t) for t in (a,b)}==set(s[:2]):matches.append(r)
            assert len(matches)==1
            r=matches[0];winner,loser=(r['response_2'],r['response_1']) if r['preference_strength']>0 else (r['response_1'],r['response_2'])
            assert p['category']==r['split']
        a,b=(winner,loser) if p['gold']==1 else (loser,winner)
        assert s[0]==SINGLE_JUDGE.format(prompt=q,response=a) and s[1]==SINGLE_JUDGE.format(prompt=q,response=b)
        assert s[2]==PAIR_JUDGE.format(question=q,a=a,b=b) and s[3]==PAIR_JUDGE.format(question=q,a=b,b=a)
        counts[p['bench']+' gold_A='+str(p['gold'])]+=1
    from policy import test
    test()
    (HERE/'audit.json').write_text(json.dumps(dict(gold_and_template_checks=len(pairs),counts=counts,
        source_sha256={p.name:hashlib.sha256(p.read_bytes()).hexdigest() for p in [Path('/private/tmp/e21-ppe.parquet'),Path('/private/tmp/e21-pref.gz')]}),indent=2))
    print(counts)
if __name__=='__main__':main()
