"""Post-hoc robustness to how equally ranked candidates are ordered; no new calls."""
import random,json
import numpy as np
from report import REPORT,load,table,rho,compare,fmt,effect
from procedure import DEST,PAIRS,next_choices,vote,rank
from stopping import D

def main():
    stories=load(DEST/'hanna.json')['data'];extra=load(D/'labels.json');learned=load(DEST/'freeze.json')['hanna']
    raw=load(DEST/'observations.json');inputs={'Relevance':(stories,raw['base'],raw['votes'])}
    for name,g in extra.items():
        s=load(D/(name+'.json'));inputs[name]=(g,s['base'],s['votes'])
    results={};diffs=[];original=[];canonical=[];matched=[]
    for name,(data,base,vs) in inputs.items():
        ds=[];base_gap=[];first=[];parent_gap=[];perseed=np.zeros(20)
        for d,row in data.items():
            y=row['gold'];p=base[d];a=np.array([vote(p,i,j) for i,j in PAIRS]);b=np.array([vs[d][f'{i}-{j}']['win'] for i,j in PAIRS])
            cell=[];against=[];relative=[]
            for seed in range(-1,20):
                order=list(range(6));random.Random('e17'+d if seed==-1 else f'robust{seed}'+d).shuffle(order)
                j=min(order,key=lambda z:abs(p[PAIRS[z][0]]-p[PAIRS[z][1]]))
                j,event,ix=next_choices(p,b[j],order)
                def score(policy):return rho(y,rank(a,b,[j,ix[policy[event]]]))
                dynamic=score(learned['adaptive']);static=score(learned['static'])
                if seed==-1:first.append(dynamic-static);continue
                cell.append(dynamic-static);relative.append(dynamic-score(learned['ancestry'][0]));against.append(dynamic-rho(y,p))
            ds.append(np.mean(cell));base_gap.append(np.mean(against));perseed+=np.array(cell)/len(data);parent_gap.append(np.mean(relative))
        def interval(xs):return compare([np.array(xs)],[np.zeros(len(xs))])
        results[name]=dict(canonical=interval(first),mean_seeds=interval(ds),versus_original=interval(base_gap),versus_parent=interval(parent_gap),positive_seeds=int(sum(perseed>0)),min=float(perseed.min()),max=float(perseed.max()))
        diffs.append(ds);original.append(base_gap);canonical.append(first);matched.append(parent_gap)
    # Same prompt order is required to avoid treating three criteria as 288 distinct prompts.
    ids=list(stories);assert all(list(rows)==ids for rows,_,_ in inputs.values())
    results['criteria_macro']={k:interval(np.mean(v,axis=0)) for k,v in [('canonical',canonical),('mean_seeds',diffs),('versus_original',original),('versus_parent',matched)]}
    (DEST/'robustness.json').write_text(json.dumps(results,indent=2))
    h='<details><summary>Post-hoc robustness · Does it matter which tied pair goes first?</summary><p>Hold the learned and static policies fixed. Replay the same stored judgments under 20 alternate orders for breaking equal score margins. The interval resamples the 96 prompts and keeps all seed and criterion repeats from that prompt together.</p>'
    h+=table(['Criterion','Default adaptive − static','Average across 20 orders [95% interval]','Positive orders','Adaptive − own parent'],[[k,effect(v['canonical']),effect(v['mean_seeds']),str(v['positive_seeds'])+' / 20' if 'positive_seeds' in v else '—',effect(v['versus_parent'])] for k,v in results.items()])+'</details>'
    text=REPORT.read_text();REPORT.write_text(text.replace('<details><summary>Source splits',h+'<details><summary>Source splits'))
if __name__=='__main__':main()
