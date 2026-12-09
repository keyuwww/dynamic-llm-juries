"""Restrict a new judging procedure to the original judge's tied groups."""
import asyncio
import fcntl
from itertools import combinations
from statistics import mean
import re
import time
import numpy as np
from report import rho
from scoped import e

D=e.OUT/'ties'
TASKS=('tc','pc','newsroom','summeval')
PAIRS=list(combinations(range(4),2))

def prepare(task):
    dialogue=task in ('tc','pc')
    ref=e.OUT if dialogue else e.HERE.parent/'e10_rubric_search/results'
    m=e.load(ref/'manifest.json');base={};data={};plans={}
    for k,row in m['data'][task].items():
        if dialogue:
            data[k]=dict(source='Background: '+row['background']+'\nDialogue: '+row['context'],texts=[r['text'] for r in row['replies']],gold=[r['gold'] for r in row['replies']])
        else:data[k]=dict(source='Article: '+row[0]['article'],texts=[r['summary'] for r in row],gold=[r['gold'] for r in row])
    for fold in range(3):
        slug=f'{task}-{fold}';sp=m['plans'][slug].copy();plans[slug]=sp
        if not dialogue:sp['train']=sorted(set(data)-set(sp['test'])-set(sp['dev']))
        t=e.load(ref/slug/'test.json')
        if dialogue:base.update(t['']['scores'])
        else:
            for i,k in enumerate(sp['test']):base[k]=t['neutral']['pred'][4*i:4*i+4]
    assert set(base)==set(data) and all(all(float(v).is_integer() for v in p) for p in base.values())
    return data,base,plans

def decode(s):
    s=s.strip().strip('*').strip()
    m=re.fullmatch(r'(?:answer\s*:\s*)?([AB])[.!]?',s,re.I)
    return m[1].upper() if m else None

def ranked(parent, outcomes, restricted):
    votes=[[] for _ in parent]
    for i,j in PAIRS:
        if restricted and parent[i]!=parent[j]:continue
        v=outcomes[f'{i}-{j}']['win']
        votes[i].append(v);votes[j].append(1-v)
    scores=[(parent[i] if restricted else 0)+.2*(mean(v) if v else .5) for i,v in enumerate(votes)]
    if restricted:assert all((parent[i]-parent[j])*(scores[i]-scores[j])>0 for i,j in PAIRS if parent[i]!=parent[j])
    return scores

async def main(tasks=TASKS,destination=D,load_task=prepare,minimum=None):
    destination.mkdir(exist_ok=True)
    engine=e.Engine(e.OUT,budget=5.94);await engine.init()
    start=engine.spent;decisions=[]
    async def call(text,phase,seed=None,cap=16):
        if time.time()>e.DEADLINE-60:raise RuntimeError('E15 deadline')
        rec=await engine.call('9b',[dict(role='user',content=text)],dict(phase='e15-'+phase),seed=seed,max_tokens=cap)
        return rec['response']['outputs'][0]['text'].strip()
    for task in tasks:
        loc=destination/task;loc.mkdir(exist_ok=True)
        if (loc/'complete.json').exists():
            decisions.append(e.load(loc/'complete.json'));continue
        opening=engine.spent;reserve=minimum if minimum is not None else (.7 if task in ('tc','pc') else 1.45)
        if 5.94-opening<reserve:
            decisions.append(dict(task=task,admitted=False,opening=opening,reserve=reserve));continue
        data,base,plans=load_task(task)
        aspect={'tc':'overall next-reply quality','pc':'overall next-reply quality','newsroom':'summary relevance','summeval':'summary coherence','webnlg':'semantic fidelity to the supplied facts'}[task]
        async def panel(ids,rubric,phase,all_pairs=False,training=False):
            todo=[(d,i,j) for d in ids for i,j in PAIRS if (all_pairs or base[d][i]==base[d][j]) and (not training or data[d]['gold'][i]!=data[d]['gold'][j])]
            async def assess(d,i,j):
                row=data[d]
                def msg(a,b):
                    return (f'Compare these two candidates solely on {aspect} using the supplied context. Which is better?\n'
                            f'Additional guidance:\n{rubric}\n{row["source"]}\nCandidate A:\n{row["texts"][a]}\nCandidate B:\n{row["texts"][b]}\nReturn only A or B.')
                f,r=await asyncio.gather(call(msg(i,j),phase),call(msg(j,i),phase))
                left,right=decode(f),decode(r)
                votes=[.5 if left is None else float(left=='A'),.5 if right is None else float(right=='B')]
                return dict(outputs=[f,r],valid=[left is not None,right is not None],win=mean(votes))
            res=await asyncio.gather(*(assess(*x) for x in todo))
            bad=sum(v['valid'].count(False) for v in res)
            if res and bad>.05*2*len(res):raise RuntimeError(f'Pairwise format drift: {bad} / {2*len(res)}')
            out={d:{} for d in ids}
            for (d,i,j),v in zip(todo,res):out[d][f'{i}-{j}']=v
            return out
        for slug,sp in plans.items():
            path=loc/(slug+'-freeze.json')
            if path.exists():continue
            lineage=[''];history=[];used=set()
            for rnd in range(2):
                scores=await panel(sp['train'],lineage[-1],'train',training=True);errors=[]
                for d,vals in scores.items():
                    if d in used:continue
                    row=data[d]
                    for key,rec in vals.items():
                        if not all(rec['valid']):continue
                        i,j=map(int,key.split('-'));gap=row['gold'][i]-row['gold'][j]
                        agreement=(2*rec['win']-1)*np.sign(gap)
                        if agreement<=0:errors.append((int(agreement<0),abs(gap),d,i,j,rec))
                if not errors:
                    lineage.append(lineage[-1]);history.append(dict(note='',scores=scores));continue
                _,_,d,i,j,rec=max(errors,key=lambda x:x[:5]);row=data[d];used.add(d)
                msg=(f'Give one conditional rule for comparing two candidates on {aspect} when a pointwise judge tied them. '
                     'Generalize from this training error, avoid names and topic-specific rules. At most 30 words. Return only the rule or SKIP. '
                     f'\nPrior rules:\n{lineage[-1]}\n{row["source"]}\nA: {row["texts"][i]}\nB: {row["texts"][j]}\n'
                     f'Human ratings A {row["gold"][i]:.2f}, B {row["gold"][j]:.2f}. '
                     f'Judge chose {rec["outputs"][0]} in this ordering and {rec["outputs"][1]} with positions reversed.')
                note=await call(msg,'lesson',3800+rnd,180)
                valid=bool(note) and not note.upper().startswith('SKIP') and len(note.split())<=40
                lineage.append((lineage[-1]+'\n- '+note).strip() if valid else lineage[-1])
                history.append(dict(doc=d,i=i,j=j,note=note,scores=scores))
            dev=[await panel(sp['dev'],rub,'dev') for rub in lineage]
            values=[mean(rho(data[d]['gold'],ranked(base[d],s[d],True)) for d in sp['dev']) for s in dev]
            e.save(path,dict(lineage=lineage,history=history,dev=dev,dev_rho=values,selected=int(np.argmax(values))))
        for slug,sp in plans.items():
            path=loc/(slug+'-test.json')
            if path.exists():continue
            f=e.load(loc/(slug+'-freeze.json'))
            standard=await panel(sp['test'],'','test',all_pairs=True)
            selected=await panel(sp['test'],f['lineage'][f['selected']],'test')
            e.save(path,dict(standard=standard,selected=selected))
        state=dict(task=task,admitted=True,opening=opening,spent=engine.spent-opening,reserve=reserve)
        e.save(loc/'complete.json',state);decisions.append(state);print('E15 completed',task,engine.spent,flush=True)
    assert not engine.saved.unresolved()
    e.save(destination/'completion.json',dict(decisions=decisions,calls=engine.calls,total_cost=engine.spent,finished=time.time(),opening=start))
if __name__=='__main__':
    with (e.OUT/'lock').open('a') as lock:
        fcntl.flock(lock,fcntl.LOCK_EX)
        assert (e.OUT/'seed-200/completion.json').exists() or (e.OUT/'seed-skipped.json').exists()
        asyncio.run(main())
