"""E13 counterexample evidence x edit scope, conditional on the E12 second update."""
import asyncio
import fcntl
import importlib.util
import random
import time
from pathlib import Path
from statistics import mean
import numpy as np

spec=importlib.util.spec_from_file_location('e12',Path(__file__).with_name('run.py'))
e=importlib.util.module_from_spec(spec);spec.loader.exec_module(e)
OUT=e.OUT/'scoped'
CELLS=('regression_local','random_local','regression_full','random_full')

async def main():
    OUT.mkdir(exist_ok=True)
    status=e.load(e.OUT/'completion.json')
    if 5.94-status['cost']<2.20:
        e.save(OUT/'skipped.json',dict(reason='Preregistered reserve',opening_cost=status['cost']));return
    m=e.load(e.OUT/'manifest.json')
    engine=e.Engine(e.OUT,budget=5.94);await engine.init()
    async def ask(prompt,phase,seed=None,cap=32):
        if time.time()>e.DEADLINE-60:raise RuntimeError('E13 deadline')
        out=await engine.call('9b',[dict(role='user',content=prompt)],dict(phase='e13-'+phase),seed=seed,max_tokens=cap)
        return out['response']['outputs'][0]['text'].strip()
    async def grade(docs,ids,rubric,phase):
        raw=await asyncio.gather(*(ask(e.prompt(docs[d],r['text'],rubric),phase) for d in ids for r in docs[d]['replies']))
        vals=[e.parse(x) for x in raw];bad=[i for i,x in enumerate(vals) if x is None]
        if len(bad)>.05*len(vals):raise RuntimeError('Score formatting failure')
        return dict(scores={d:[3 if v is None else v for v in vals[i*4:i*4+4]] for i,d in enumerate(ids)},invalid=bad)
    for slug,sp in m['plans'].items():
        dest=OUT/slug;dest.mkdir(exist_ok=True)
        if (dest/'freeze.json').exists():continue
        docs=m['data'][slug.split('-')[0]]
        old=e.load(e.OUT/slug/'freeze.json')
        arm=old['arms']['behavior'];path=arm['path'];parent=path[2]
        panels=[await grade(docs,sp['train'],rub,'discovery') for rub in path]
        shown={r[k] for r in arm['rounds'] for k in ('anchor','partner')}
        pairs=[]
        for index,d in enumerate(sp['train']):
            if d in shown or any(any(i//4==index for i in p['invalid']) for p in panels):continue
            rows=docs[d]['replies']
            for i,hi in enumerate(rows):
                for j,lo in enumerate(rows):
                    if hi['gold']<=lo['gold']:continue
                    ok=[p['scores'][d][i]>p['scores'][d][j] for p in panels]
                    pairs.append(dict(d=d,i=i,j=j,gap=hi['gold']-lo['gold'],ok=ok))
        failures=[x for x in pairs if x['ok'][1] and not x['ok'][2]]
        def example(x):
            d=x['d'];doc=docs[d];i,j=x['i'],x['j']
            items=[]
            for idx in (i,j):
                row=doc['replies'][idx]
                items.append(f"Reply: {row['text']} (human {row['gold']:.2f}; before latest rule {panels[1]['scores'][d][idx]}, after it {panels[2]['scores'][d][idx]}).")
            return 'Background: '+doc['background']+'\nDialogue: '+doc['context']+'\n'+'\n'.join(items)
        eligible=bool(failures and path[1]!=parent)
        cells={};examples={}
        if eligible:
            witness=max(failures,key=lambda x:(not x['ok'][0],x['gap']))
            # A separate conversation avoids showing the same case in both conditions.
            rng=random.Random('e13'+slug)
            ctrl=rng.choice([x for x in pairs if x['d']!=witness['d']])
            a=arm['rounds'][1]['anchor'];inc=old['incidents'][a]
            examples=dict(anchor=dict(d=a,i=inc['i'],j=inc['j']),regression=witness,random=ctrl)
        for cell in CELLS:
            ev,scope=cell.split('_');rub=parent;reply='';valid=False
            if eligible:
                instruction=('Change only the latest rule. Return only its replacement in at most 40 words.' if scope=='local'
                             else 'Rewrite the entire learned rubric. Return the complete rubric in at most 80 words.')
                msg=('Improve an overall dialogue-quality judge. Use the two labeled training comparisons to clarify when its guidance applies. '
                     'Preserve earlier useful distinctions, avoid specific topics, and output SKIP if no edit is supported. '+instruction+
                     '\nPrior rules before the latest addition:\n'+path[1]+'\nLatest rule:\n'+arm['rounds'][1]['note']+
                     '\nComparison 1:\n'+example(examples['anchor'])+'\nComparison 2:\n'+example(examples[ev]))
                reply=await ask(msg,'edit',2400+int(slug[-1]),240)
                candidate=(path[1]+'\n- '+reply).strip() if scope=='local' else reply
                valid=bool(reply.strip()) and not reply.upper().startswith('SKIP') and len(candidate.split())<=80 and (scope=='full' or len(reply.split())<=40)
                if valid:rub=candidate
            dev=await grade(docs,sp['dev'],rub,'dev')
            rho=mean(e.corr([r['gold'] for r in docs[d]['replies']],dev['scores'][d]) for d in sp['dev'])
            cells[cell]=dict(rubric=rub,raw=reply,valid=valid,dev=dev,dev_rho=rho,deploy=rub if rho>arm['dev_rho'][2] else parent)
        e.save(dest/'freeze.json',dict(parent=parent,first=path[1],eligible=eligible,examples=examples,cells=cells,train_scores=panels,regressions=len(failures)))
        print('frozen E13',slug,round(engine.spent,3),flush=True)
    for slug,sp in m['plans'].items():
        dest=OUT/slug
        if (dest/'test.json').exists():continue
        docs=m['data'][slug.split('-')[0]];fr=e.load(dest/'freeze.json')
        rubrics={fr['parent'],fr['first'],'',*(c['rubric'] for c in fr['cells'].values())}
        e.save(dest/'test.json',{r:await grade(docs,sp['test'],r,'test') for r in sorted(rubrics)})
    assert not engine.saved.unresolved()
    e.save(OUT/'completion.json',dict(calls=engine.calls,cost=engine.spent,finished=time.time()))
if __name__=='__main__':
    with (e.OUT/'lock').open('a') as lock:
        fcntl.flock(lock,fcntl.LOCK_EX|fcntl.LOCK_NB)
        asyncio.run(main())
