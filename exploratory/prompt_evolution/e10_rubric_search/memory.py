"""E11: compare incident curricula and update representations under a shared ledger."""
import asyncio
from collections import defaultdict
import fcntl
from itertools import combinations
import random
import time
from statistics import mean

import numpy as np
from sklearn.cluster import KMeans
from sklearn.metrics import silhouette_score
import torch
from sentence_transformers import SentenceTransformer

from run import ASPECT,DEADLINE,OUT,REF,Engine,Path,load,metric,parse,save

DEST=OUT/'memory'
REV='1110a243fdf4706b3f48f1d95db1a4f5529b4d41'
CANDIDATES=('semantic_append','semantic_rewrite','shuffle_append','shuffle_rewrite','score_only','protected')
def append(parent,note):
    return '\n'.join(x for x in (parent,'- '+note if note else '') if x)
def worst(rows,pred):
    pairs=[]
    for i,j in combinations(range(len(rows)),2):
        if rows[i]['gold']<rows[j]['gold']:i,j=j,i
        gap=rows[i]['gold']-rows[j]['gold']
        if gap>0 and pred[i]<=pred[j]:
            pairs.append((gap,pred[j]-pred[i],i,j))
    return max(pairs) if pairs else None
def schedule(inc,vectors,seed):
    if len(inc)<3:return [],[],dict(labels=[],reason='fewer than three incidents')
    labels=KMeans(n_clusters=min(3,len(inc)),n_init=20,random_state=seed).fit_predict(vectors)
    groups=defaultdict(list)
    for i,g in enumerate(labels):groups[int(g)].append(i)
    elig=sorted([g for g,idx in groups.items() if len(idx)>=3],key=lambda g:(-mean(inc[i]['gap'] for i in groups[g]),g))
    order=list(range(len(inc)));rng=random.Random(seed);rng.shuffle(order)
    semantic=[];shuffled=[];offset=0
    for g in elig:
        ids=groups[g];center=vectors[ids].mean(0);center=center/(np.linalg.norm(center)+1e-12)
        near=sorted(ids,key=lambda i:-float(vectors[i]@center))
        semantic.append(dict(cluster=g,size=len(ids),shown=near[:2],witness=near[2]))
        random_group=order[offset:offset+len(ids)];offset+=len(ids)
        shuffled.append(dict(cluster=g,size=len(random_group),shown=random_group[:2],witness=random_group[2]))
    return semantic,shuffled,dict(labels=labels.tolist(),silhouette=float(silhouette_score(vectors,labels,metric='cosine')) if 1<len(groups)<len(inc) else None)
async def main():
    # E10 and E11 never dispatch concurrently and share one cache and spending cap.
    DEST.mkdir(exist_ok=True);state=load(OUT/'completion.json')
    ledger=Engine(OUT,budget=19.90);await ledger.init()
    torch.set_num_threads(2);model=SentenceTransformer(str(Path.home()/'.cache/huggingface/hub/models--sentence-transformers--all-MiniLM-L6-v2/snapshots'/REV),device='cpu',local_files_only=True)
    manifest=load(OUT/'manifest.json');run_order=[f'{n}-{f}' for f in range(3) for n in ('newsroom','summeval')]
    async def ask(prompt,phase,seed=None,cap=32):
        if time.time()>DEADLINE-90:raise RuntimeError('Time cap')
        rec=await ledger.call('9b',[dict(role='user',content=prompt)],dict(phase='memory-'+phase),seed=seed,max_tokens=cap)
        return rec['response']['outputs'][0]['text'].strip()
    def get(slug):
        n=slug.split('-')[0];d=manifest['data'][n];ids=manifest['plans'][slug]
        discovery=sorted(set(d)-set(ids['dev'])-set(ids['test']))
        assert not (set(discovery)&set(ids['test'])) and not (set(discovery)&set(ids['dev']))
        return n,d,ids,discovery
    async def grade(n,rubric,rows,phase):
        tmpl=(REF/'judge.txt').read_text().replace('[Aspect]',ASPECT[n]).replace('[Calibrated criteria for evaluating this aspect]',rubric)
        ps=[tmpl.replace('[Article and Summary to be evaluated]','Article: '+r['article']+'\nSummary: '+r['summary']) for r in rows]
        raw=await asyncio.gather(*(ask(p,phase) for p in ps));scores=[parse(s) for s in raw]
        return dict(pred=[3 if v is None else v for v in scores],invalid=[i for i,v in enumerate(scores) if v is None])
    async def freeze(slug):
        n,d,ids,discovery=get(slug);aspect=ASPECT[n];fold=int(slug[-1]);dest=DEST/slug;dest.mkdir(exist_ok=True)
        if (dest/'freeze.json').exists():return
        trainrows=sum((d[k] for k in discovery),[]);base=await grade(n,'',trainrows,'discover')
        inc=[]
        for k,doc in enumerate(discovery):
            pred=base['pred'][4*k:4*k+4]
            if any(4*k<=j<4*k+4 for j in base['invalid']):continue
            v=worst(d[doc],pred)
            if v:
                gap,_,i,j=v
                inc.append(dict(doc=doc,i=i,j=j,gap=gap,baseline=pred))
        def evidence(x):
            rs=d[x['doc']];i,j=x['i'],x['j']
            return (f"Article: {rs[i]['article']}\nHuman-preferred summary: {rs[i]['summary']}\nHuman score {rs[i]['gold']:.2f}; neutral judge {x['baseline'][i]}."
                +f"\nLower-rated summary: {rs[j]['summary']}\nHuman score {rs[j]['gold']:.2f}; neutral judge {x['baseline'][j]}.")
        async def diagnosis(x):
            return await ask(f'Describe ONE plausible criterion-level distinction in {aspect} accounting for this ranking disagreement in at most 25 words. Abstract away the topic, names and numbers. Give the specific contrast between the summaries. No advice or preamble.\n'+evidence(x),'diagnose',cap=96)
        diags=await asyncio.gather(*(diagnosis(x) for x in inc))
        for x,txt in zip(inc,diags):x['diagnosis']=txt
        inc=[x for x in inc if x['diagnosis']]
        vec=model.encode([x['diagnosis'] for x in inc],normalize_embeddings=True,show_progress_bar=False) if inc else np.empty((0,384))
        semantic,shuffled,cluster=schedule(inc,vec,816+fold)
        save(dest/'discovery.json',dict(incidents=inc,embedding=REV,cluster=cluster,semantic=semantic,shuffle=shuffled,discovery_ids=discovery,baseline=base))
        paths={k:[''] for k in CANDIDATES};history=[];protected_ids=set()
        devrows=sum((d[k] for k in ids['dev']),[])
        for round_no,(sg,rg) in enumerate(zip(semantic,shuffled),1):
            async def lesson(g):
                ev='\n\n'.join(evidence(inc[k])+'\nPossible distinction: '+inc[k]['diagnosis'] for k in g['shown'])
                txt=await ask(f'Infer one reusable, conditional {aspect} judging check supported by BOTH training comparisons. Use at most 25 words, no names, numbers, bullets, explanation or restatement. If they teach no common actionable check return SKIP.\n'+ev,'lesson',5100+round_no,200)
                txt=txt.strip(' \t\n-*');return txt if 0<len(txt.split())<=40 and not txt.upper().startswith('SKIP') else ''
            notes=await asyncio.gather(lesson(sg),lesson(rg))
            assert all(g['witness'] not in g['shown'] for g in (sg,rg))
            async def rewrite(parent,note):
                if not parent or not note:return append(parent,note)
                text=await ask(f'Rewrite the entire learned {aspect} rubric to integrate the new lesson, keeping useful earlier guidance. Return only concise judging instructions in at most {round_no*30} words.\nPrevious rubric:\n{parent}\nNew lesson:\n{note}','rewrite',6100+round_no,384)
                return text if 0<len(text.split())<=round_no*40 else parent
            for family,note in zip(('semantic','shuffle'),notes):
                ak=family+'_append';rk=family+'_rewrite';paths[ak].append(append(paths[ak][-1],note));paths[rk].append(await rewrite(paths[rk][-1],note))
            wids=[g['witness'] for g in semantic[:round_no]]
            witnesses=sum(([d[inc[i]['doc']][inc[i]['i']],d[inc[i]['doc']][inc[i]['j']]] for i in wids),[])
            guards={}
            for name in ('score_only','protected'):
                parent=paths[name][-1];note=notes[0]
                opts={'parent':parent,'append':append(parent,note),'rewrite':await rewrite(parent,note)}
                scores={}
                for op,rub in opts.items():
                    dev,wit=await asyncio.gather(grade(n,rub,devrows,'dev'),grade(n,rub,witnesses,'witness'))
                    correct={wi for j,wi in enumerate(wids) if wit['pred'][2*j]>wit['pred'][2*j+1] and not ({2*j,2*j+1}&set(wit['invalid']))}
                    scores[op]=dict(dev=metric(n,devrows,dev['pred']),witness_correct=sorted(correct))
                open_choice=max(scores,key=lambda k:scores[k]['dev'])
                allowed=[k for k in opts if name!='protected' or protected_ids<=set(scores[k]['witness_correct'])]
                assert 'parent' in allowed
                choice=max(allowed,key=lambda k:scores[k]['dev'])
                guards[name]=dict(choice=choice,unconstrained=open_choice,protected_before=sorted(protected_ids) if name=='protected' else [],allowed=allowed,scores=scores,options=opts)
                paths[name].append(opts[choice])
                if name=='protected':protected_ids.update(scores[choice]['witness_correct'])
            history.append(dict(round=round_no,semantic=sg,shuffle=rg,notes=notes,guards=guards))
        save(dest/'freeze.json',dict(paths=paths,rounds=history,train_ids=discovery,dev_ids=ids['dev'],test_ids=ids['test']))
        print('E11 frozen',slug,len(inc),len(history),ledger.spent,flush=True)
    # Allocate projected held-out cost for every newly admitted fold, based on
    # observed exact scoring cost under E10; unused allowance stays with the user.
    from engine import unpack
    means={}
    for n in ('newsroom','summeval'):
        costs=[]
        for cost,blob in ledger.saved.db.execute('select cost,payload from calls where charged=1'):
            rec=unpack(blob)
            if rec['meta']['phase'].startswith(n+'-') and rec['meta']['phase'].endswith('-test'):costs.append(cost)
        means[n]=mean(costs)
    admitted=[];reserve=0.;decisions=[]
    for slug in run_order:
        n,d,ids,discovery=get(slug);forecast=1.3*means[n]*4*len(ids['test'])*18
        search=means[n]*1750
        decisions.append(dict(slug=slug,spent=ledger.spent,heldout_reserve=reserve,new_test_estimate=forecast,search_estimate=search))
        save(DEST/'admission.json',decisions)
        if ledger.spent+reserve+forecast+search>19.90:continue
        await freeze(slug);admitted.append(slug)
        fr=load(DEST/slug/'freeze.json');unique=len(set(sum(fr['paths'].values(),[])))-1
        reserve+=1.3*means[n]*4*len(ids['test'])*unique
    for slug in admitted:
        n,d,ids,_=get(slug);dest=DEST/slug
        fr=load(dest/'freeze.json');distinct=list(dict.fromkeys(sum(fr['paths'].values(),[])))
        rs=sum((d[k] for k in ids['test']),[]);result={}
        for rubric in distinct:result[rubric]=await grade(n,rubric,rs,'heldout')
        save(dest/'test.json',result)
    save(DEST/'completion.json',dict(admitted=admitted,all_spent=ledger.spent,memory_cost=ledger.spent-state['cost'],calls=ledger.calls,finished=time.time()))
if __name__=='__main__':
    with (OUT/'lock').open('a') as lock:
        fcntl.flock(lock,fcntl.LOCK_EX|fcntl.LOCK_NB)
        asyncio.run(asyncio.wait_for(main(),max(1,DEADLINE-time.time())))
