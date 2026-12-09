"""Check sensitivity to individual human votes in the underlying preference benchmark."""
import collections
import csv
import gzip
import hashlib
import itertools
import json
from pathlib import Path
from score import HERE, SEEDS, estimate
from policy import canonical, parse, state
from analyze import score_votes
import numpy as np
def run():
    pairs=json.loads(gzip.decompress((HERE/'pairs.json.gz').read_bytes()))
    source=collections.defaultdict(list)
    for line in gzip.open('/private/tmp/e21-pref.gz','rt'):
        row=json.loads(line)
        source[hashlib.sha256(row['prompt'].encode()).hexdigest()].append(row)
    prompts=json.loads(gzip.decompress((HERE/'prompts.json.gz').read_bytes()))
    ref={};rater_counts=collections.Counter()
    for p in pairs:
        matched=[]
        for row in source[p['id']]:
            a,b=row['response_1'],row['response_2']
            winner,loser=(b,a) if row['preference_strength']>0 else (a,b)
            first,second=(winner,loser) if p['gold'] else (loser,winner)
            body=f'[RESPONSE A]\n{first}\n\n[RESPONSE B]\n{second}\n\nWhich response is better?'
            if body not in prompts[p['hashes'][0]]:continue
            scores=[int(np.sign(v['strength']))*int(np.sign(row['preference_strength'])) for v in row['all_preferences_unprocessed']]
            matched.append(np.mean([(g+1)/2 for g in scores]))
            rater_counts[len(scores)]+=1
        assert len(matched)==1
        ref[p['id']]=matched[0]
    results=dict(n=len(pairs),unanimous_for_reference=int(sum(v==1 for v in ref.values())),rater_counts=dict(rater_counts),
        average_raw_agreement=float(np.mean(list(ref.values()))),models={})
    audit_rows=[];per_judge={}
    for m in ['qwen','llama']:
        raw={(r['h'],r['seed']):parse(r['text']) for r in map(json.loads,(HERE/(m+'.jsonl')).open())}
        assert len(raw)==6*len(pairs)
        weighted=[];unanimous=[];official=[]
        for p in pairs:
            votes=[[raw[h,s] for h in p['hashes']] for s in SEEDS]
            agree=ref[p['id']];scale=2*agree-1;w=np.zeros(6);u=np.zeros(6)
            for i,j,k in itertools.permutations(range(3)):
                signal=state(votes[i])
                if signal=='missing':continue
                ix=3 if signal=='agree' else 0
                base=score_votes(canonical(votes[j]),p['gold'])
                gain=score_votes(canonical(votes[j])+canonical(votes[k]),p['gold'])-base
                w[ix:ix+3]+=[1,.5+scale*(.5-base),scale*gain]
                u[ix:ix+3]+=[1,1-base,gain]
            weighted.append(w)
            official.append(u)
            if agree==1:unanimous.append(u)
            a,b,c=[canonical(x) for x in votes]
            audit_rows.append(dict(model=m,question_id=p['id'],human_support_for_winner=agree,
                first_state=state(votes[0]),first_credit=score_votes(a,p['gold']),
                fresh_credit=score_votes(b,p['gold']),reviewed_fresh_credit=score_votes(b+c,p['gold']),
                split_screen_roles=int(u[0]),split_error_sum=u[1],split_review_gain_sum=u[2],
                agreement_screen_roles=int(u[3]),agreement_error_sum=u[4],agreement_review_gain_sum=u[5]))
        results['models'][m]=dict(individual_raters=estimate(weighted),unanimous=estimate(unanimous))
        per_judge[m]=np.stack(official)
    # Both judges saw exactly these questions. Preserve that pairing for this post-hoc contrast.
    def split_minus_agreement(v):
        return v[...,1:3]/v[...,:1]-v[...,4:]/v[...,3:4]
    q,l=per_judge['qwen'],per_judge['llama']
    effect=split_minus_agreement(q.sum(0))-split_minus_agreement(l.sum(0))
    rng=np.random.default_rng(2221);draws=[]
    for _ in range(100):
        ix=rng.integers(len(q),size=(100,len(q)))
        draws.extend(split_minus_agreement(q[ix].sum(1))-split_minus_agreement(l[ix].sum(1)))
    bounds=np.quantile(draws,[.025,.975],axis=0)
    results['posthoc_qwen_minus_llama']={k:dict(mean=float(effect[j]),ci=bounds[:,j].tolist()) for j,k in enumerate(['risk','value'])}
    (HERE/'reference.json').write_text(json.dumps(results,indent=2,allow_nan=False))
    with gzip.open(HERE/'question-outcomes.csv.gz','wt',newline='') as f:
        writer=csv.DictWriter(f,fieldnames=list(audit_rows[0]));writer.writeheader();writer.writerows(audit_rows)
if __name__=='__main__':run()
