"""Evaluate the frozen procedure and its right to stop against same-item published data."""
from collections import Counter,defaultdict
import numpy as np,json,random
from report import D,REPORT,load,table,fmt,effect,compare,rho
from procedure import DEST,EVENTS,ACTIONS,PAIRS,cases,vote,rank,next_choices,donor
from ties import ranked
from stopping import ACT
def ci(values,base):return compare([np.array(values)],[np.array(base)])
def main():
    fr=load(DEST/'freeze.json');hm=load(DEST/'hanna.json')['data'];state=load(DEST/'completion.json');res={}
    h='<h2 id="E17">E17 · Evolve the next comparison instead of the wording</h2><p>A judge sees four pointwise scores. It reviews the closest pair, observes whether the review confirms, reverses or splits the original decision, and chooses one of five ways to pick the second pair. Each training mutation changes one event-specific rule. Every two-review policy uses eight calls for four candidates. HANNA story relevance was held out as a whole task.</p>'
    for k,f in fr.items():
        path=DEST/(k+'-results.json')
        if not path.exists():continue
        rows=load(path)
        if k=='hanna':
            obs=load(DEST/'observations.json');raw=cases(k,hm,obs['base'],obs['votes'])
        else:raw=donor(k)
        byid={r['d']:r for r in raw}
        names=['original','full','closest','static','adaptive']
        scores={a:[r[a] for r in rows] for a in names}
        parent=[byid[r['d']]['pay'][f['ancestry'][0][r['event']]] for r in rows]
        scores['parent']=parent
        pub={}
        if k=='hanna':
            for i in range(4):
                col=[rho(hm[r['d']]['gold'],np.array(hm[r['d']]['published'])[:,i]) for r in rows];scores[f'ChatGPT {i+1}']=col
                pub[i+1]=ci(scores['adaptive'],col)
        groups=defaultdict(list)
        for r,v in zip(rows,parent):groups[EVENTS[r['event']]].append(r['adaptive']-v)
        res[k]=dict(means={a:float(np.mean(v)) for a,v in scores.items()},effects={a:ci(scores['adaptive'],scores[a]) for a in ('static','original','parent')},published=pub,
                    changed=sum(r['changed'] for r in rows),n=len(rows),selected=f['selected'],events={a:dict(n=len(v),delta=float(np.mean(v))) for a,v in groups.items()})
    (DEST/'analysis.json').write_text(json.dumps(res,indent=2))
    h+=table(['Entire held-out benchmark','Original','Best static','Evolved policy','Adaptive − static','Adaptive − its own parent','Clauses kept'],[[k,*[fmt(r['means'][a]) for a in ('original','static','adaptive')],effect(r['effects']['static']),effect(r['effects']['parent']),r['selected']] for k,r in res.items()])
    if 'hanna' in res:
        x=res['hanna'];f=fr['hanna'];p=f['adaptive']
        h+='<p><b>Frozen rule for the fresh story benchmark.</b> '+', '.join(EVENTS[i]+' → '+ACTIONS[p[i]] for i in range(5))+'.</p>'
        h+=table(['Generation','Training macro ρ','Validation macro ρ','Accepted change'],[[i,fmt(a),fmt(b),'Initial static rule' if i==0 else f['mutations'][i-1]['event']+' → '+f['mutations'][i-1]['action']] for i,(a,b) in enumerate(zip(f['train'],f['dev']))])
        h+=table(['Released ChatGPT relevance score','Published evaluator on our items','E17 minus published [95% interval]'],[[f'RE {i}',fmt(x['means'][f'ChatGPT {i}']),effect(x['published'][i])] for i in range(1,5)])
    h+='<p class="small">The static comparator chooses a single action on donor validation. Own parent is the static rule from which the selected policy actually evolved. A zero-clause policy has zero gain over its own parent. <a href="../experiments/e12_repair_groups/PROCEDURE.md">Protocol</a> · <a href="https://github.com/dig-team/hanna-benchmark-asg">Published HANNA annotations and evaluator scores</a>.</p>'
    sd=D/'stopping';sf=load(sd/'freeze.json');out={}
    for st in load(sd/'completion.json')['decisions']:
        if not st['admitted']:continue
        aspect=st['aspect'];obs=load(sd/(aspect+'.json'));gold=load(sd/'labels.json')[aspect]
        scores=defaultdict(list);used=[];evs=Counter()
        for d,row in hm.items():
            y=gold[d]['gold'];p=obs['base'][d];v=obs['votes'][d];a=np.array([vote(p,i,j) for i,j in PAIRS]);b=np.array([v[f'{i}-{j}']['win'] for i,j in PAIRS]);order=list(range(6));random.Random('e17'+d).shuffle(order)
            idx=min(order,key=lambda n:abs(p[PAIRS[n][0]]-p[PAIRS[n][1]]));first,event,actions=next_choices(p,b[idx],order);assert first==idx
            for k in ('static','policy','forced'):
                rule=sf[k];op=rule[event]
                edges=[] if op==5 else [first] if op==6 else [first,actions[op]]
                scores[k].append(rho(y,rank(a,b,edges)))
                if k=='policy':
                    used.append(0 if all(i==5 for i in rule) else 1 if op>=5 else 2)
                    if op>=5:evs['stops']+=1
            scores['original'].append(rho(y,p));scores['fixed_ties'].append(rho(y,ranked(p,v,True)));scores['full'].append(rho(y,rank(a,b,range(6))))
            for i in range(4):scores[f'ChatGPT {i+1}'].append(rho(y,np.array(gold[d]['published'])[:,i]))
        out[aspect]=dict(means={k:float(np.mean(v)) for k,v in scores.items()},effects={k:ci(scores['policy'],scores[k]) for k in ('forced','static','original','ChatGPT 1','ChatGPT 2','ChatGPT 3','ChatGPT 4')},stops=evs['stops'],n=len(used),calls=float(4+2*np.mean(used)))
    (sd/'analysis.json').write_text(json.dumps(out,indent=2))
    h+='<h2 id="E18">E18 · Can the procedure learn to stop?</h2><p>Two new actions let a judge keep the original order or use only the first review. The policy is frozen on five donor corpora. Coherence and engagement are separate human rating dimensions on the same 96 story prompts as E17. A policy that chooses stop in training may still encounter few matching situations at test time.</p>'
    h+=table(['New criterion','Original','Forced-two E17','Stop-capable E18','E18 − E17 [95% interval]','Stops / prompts','Mean calls per context'],[[k,*[fmt(r['means'][a]) for a in ('original','forced','policy')],effect(r['effects']['forced']),f"{r['stops']} / {r['n']}",f"{r['calls']:.2f}"] for k,r in out.items()])
    h+=table(['Criterion','Fixed tie-break','E18','ChatGPT 1','ChatGPT 2','ChatGPT 3','ChatGPT 4'],[[k,*[fmt(r['means'][a]) for a in ('fixed_ties','policy','ChatGPT 1','ChatGPT 2','ChatGPT 3','ChatGPT 4')]] for k,r in out.items()])
    h+='<p class="small">Frozen event actions: '+', '.join(EVENTS[i]+' → '+ACT[a] for i,a in enumerate(sf['policy']))+'. <a href="../experiments/e12_repair_groups/STOP.md">Stopping protocol</a>.</p>'
    text=REPORT.read_text();REPORT.write_text(text.replace('<details><summary>Source splits',h+'<details><summary>Source splits'))
if __name__=='__main__':main()
