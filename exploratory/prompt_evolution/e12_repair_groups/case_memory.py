"""Adjudicate only split votes; compare three memories under the same judge."""
import asyncio
import fcntl
import time
from ties import e,prepare,PAIRS,decode

D=e.OUT/'case-memory'
async def main():
    D.mkdir(exist_ok=True);engine=e.Engine(e.OUT,budget=5.94);await engine.init()
    states=[]
    async def ask(txt,phase,seed=None,cap=16):
        if time.time()>e.DEADLINE-60:raise RuntimeError('Deadline')
        rec=await engine.call('9b',[dict(role='user',content=txt)],dict(phase='e16-'+phase),seed=seed,max_tokens=cap)
        return rec['response']['outputs'][0]['text'].strip()
    for task in ('webnlg','tc','pc'):
        base_dir=e.OUT/('external' if task=='webnlg' else 'ties');sourced=base_dir/task
        dest=D/task;dest.mkdir(exist_ok=True);opening=engine.spent
        if (dest/'completion.json').exists():states.append(e.load(dest/'completion.json'));continue
        if not (sourced/'complete.json').exists() or 5.94-opening<.4:
            states.append(dict(task=task,admitted=False,opening=opening));continue
        if task=='webnlg':
            m=e.load(base_dir/'manifest.json');docs=m['data'];plans=m['plans'];aspect='semantic fidelity to the supplied facts'
        else:docs,_,plans=prepare(task);aspect='overall next-reply quality'
        for slug,sp in plans.items():
            path=dest/(slug+'-freeze.json')
            if path.exists():continue
            f=e.load(sourced/(slug+'-freeze.json'));choices=[]
            for d,edges in f['history'][0]['scores'].items():
                assert d in sp['train'];y=docs[d]['gold']
                for edge,rec in edges.items():
                    i,j=map(int,edge.split('-'))
                    if y[j]>y[i]:i,j=j,i
                    if y[i]>y[j] and rec['win']==.5 and all(rec['valid']):choices.append((y[i]-y[j],d,i,j))
            if choices:
                gap,d,i,j=max(choices);row=docs[d]
                case=(row['source']+'\nHuman-preferred example output:\n'+row['texts'][i]+f"\nHuman rating: {row['gold'][i]:.2f}"+
                      '\nOther example output:\n'+row['texts'][j]+f"\nHuman rating: {row['gold'][j]:.2f}")
                note=await ask(f'Distill one conditional rule for choosing between two outputs on {aspect} from the following human-ranked example. '
                               'Remove names and specific details; use at most 30 words. Return only the rule or SKIP.\n'+case,'distill',2193,160)
                memory=dict(empty='',lesson=note if note and not note.upper().startswith('SKIP') and len(note.split())<=40 else '',worked=case)
                witness=dict(d=d,i=i,j=j,gap=gap)
            else:memory=dict(empty='',lesson='',worked='');witness=None
            e.save(path,dict(memory=memory,witness=witness))
        for slug,sp in plans.items():
            path=dest/(slug+'-test.json')
            if path.exists():continue
            f=e.load(dest/(slug+'-freeze.json'));old=e.load(sourced/(slug+'-test.json'))
            eligible=[(d,edge) for d,edges in old['selected'].items() for edge in edges if old['standard'][d][edge]['win']==.5 and all(old['standard'][d][edge]['valid'])]
            async def one(d,edge,mem):
                i,j=map(int,edge.split('-'));row=docs[d]
                def prompt(a,b):
                    return (f'Independently adjudicate this close comparison on {aspect}. Check what each candidate contributes against the supplied input; compare their strongest merits and errors before deciding. '
                            'Apply prior evidence only when relevant.\nPrior evidence:\n'+mem+'\nCurrent input:\n'+row['source']+
                            '\nCandidate A:\n'+row['texts'][a]+'\nCandidate B:\n'+row['texts'][b]+'\nChoose the better candidate. Output only A or B.')
                outputs=await asyncio.gather(ask(prompt(i,j),'judge'),ask(prompt(j,i),'judge'))
                l,r=map(decode,outputs)
                return dict(outputs=outputs,valid=[l is not None,r is not None],win=((.5 if l is None else float(l=='A'))+(.5 if r is None else float(r=='B')))/2)
            arms={}
            for arm,mem in f['memory'].items():
                res=(await asyncio.gather(*(one(d,edge,mem) for d,edge in eligible))) if f['witness'] else [old['standard'][d][edge] for d,edge in eligible]
                if res and sum(x['valid'].count(False) for x in res)>.10*len(res):raise RuntimeError('E16 format error')
                bydoc={d:{} for d in sp['test']}
                for (d,edge),r in zip(eligible,res):bydoc[d][edge]=r
                arms[arm]=bydoc
            e.save(path,dict(eligible=eligible,arms=arms))
        state=dict(task=task,admitted=True,cost=engine.spent-opening,opening=opening)
        states.append(state);e.save(dest/'completion.json',state)
    assert not engine.saved.unresolved()
    e.save(D/'completion.json',dict(decisions=states,total_cost=engine.spent,calls=engine.calls,finished=time.time()))
if __name__=='__main__':
    with (e.OUT/'lock').open('a') as lock:
        fcntl.flock(lock,fcntl.LOCK_EX)
        assert (e.OUT/'external/completion.json').exists() or (e.OUT/'external/skipped.json').exists()
        asyncio.run(main())
