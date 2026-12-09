"""Freeze an append-only memory on three training incidents, then test its final state."""
import asyncio
import fcntl
from round_merge import OUT as MERGE, HERE, PRIOR, SOURCE, old, Engine, grade, SEEDS, ARMS, qid, cached, scored, propose, compare

OUT=HERE/'results/lesson_memory'

async def run():
    prior_design=old.read(MERGE/'design.json')
    scopes=prior_design['scopes']
    spec=dict(prior_design,policy='Append up to one new conditional note per specialty per round (35 words maximum). After round 1 skip a specialty if both seed verdicts are correct. Never rewrite or delete notes. Primary endpoint is round 3.')
    old.dump(OUT/'design.json',spec)
    m=old.read(SOURCE)
    items=[dict(x,branch=False) for x in m['items'] if x['category']=='code']
    baseline=old.read(PRIOR/'design.json')['rubrics']['published']
    references={name:{r['key']:r for r in old.read(MERGE/(name+'_scores.json'))} for name in ('concat','round_3')}
    test=[x for x in items if qid(x) in scopes['all']]
    assert {x['key'] for x in test}==set(references['concat'])==set(references['round_3'])
    assert len(test)==320 and not set(scopes['all']).intersection(SEEDS.values())
    seeds={k:[x for x in items if qid(x)==q] for k,q in SEEDS.items()}
    assert not {x['component'] for x in test}.intersection(x['component'] for xs in seeds.values() for x in xs)
    evidence=old.read(MERGE/'round_1.json')['proposals']
    witnesses={'ordering':'A stable primary sort preserves a prior ordering within ties.', **{k:v['witness'] for k,v in ARMS.items()}}
    engine=Engine(OUT,budget=2)
    engine.sem=asyncio.Semaphore(40)
    await engine.init()
    seed_phases={}
    notes=[]
    rubric=baseline
    for i in range(1,4):
        before=notes.copy()
        decisions={}
        for k in SEEDS:
            feedback=[]
            if i>1:
                phase=seed_phases.setdefault((k,rubric),f'seed_{i}_{k}')
                rows=await grade(engine,m,old,rubric,seeds[k],phase)
                records=cached(engine.saved.db)
                for x,r in zip(seeds[k],rows):
                    feedback.append(dict(program=x['conv'],expected=x['gold'],verdict=scored(r,records,phase),analysis=records[phase,x['key']][1]))
                if all(f['expected']==f['verdict'] for f in feedback):
                    decisions[k]=dict(action='skip: both seed judgments correct')
                    continue
            draft=await propose(engine,'Convert this verified training experience into at most ONE reusable Python judging note. Start with the situation in which the note applies; describe a concrete check or justified inference. Return plain text under 35 words, or SKIP if memory already covers it. Do not name the seed, copy examples, add new evaluation criteria, or restate other notes.',
                      dict(category=k,memory=before,initial_edit=evidence[k],verified=witnesses[k],current_feedback=feedback),f'add_{i}_{k}',7300+10*i+SEEDS[k])
            forbidden=('sort_array','decode_cyclic','factorize(')
            ok=draft.upper().strip(' .')!='SKIP' and len(draft.split())<=35 and draft not in before+notes and not any(s in draft for s in forbidden)
            decisions[k]=dict(action='append' if ok else 'skip',proposal=draft)
            if ok:notes.append(draft)
        assert notes[:len(before)]==before
        rubric=('[Lessons from previous judgments — use only when applicable]\n'+'\n'.join('- '+s for s in notes)+'\n\n'+baseline) if notes else baseline
        old.dump(OUT/f'round_{i}.json',dict(decisions=decisions,notes=notes,rubric=rubric))
        print('round',i,len(notes),'stored notes',flush=True)
    rows=await grade(engine,m,old,rubric,test,'memory_final')
    logs=cached(engine.saved.db)
    for r in rows:r['edited']=scored(r,logs,'memory_final')
    old.dump(OUT/'scores.json',rows)
    out={}
    for name in ('published','concat','round_3'):
        ref=references['concat' if name=='published' else name]
        field,strict=('baseline','base_strict') if name=='published' else ('edited','correct')
        pairs=[dict(r,baseline=ref[r['key']][field],base_strict=ref[r['key']][strict]) for r in rows]
        out[name]={g:compare([r for r in pairs if qid(r) in ids]) for g,ids in scopes.items()}
    old.dump(OUT/'summary.json',dict(comparisons=out,cost=engine.spent))
    print(out['published']['all'],flush=True)

if __name__=='__main__':
    OUT.mkdir(exist_ok=True)
    with (OUT/'lock').open('a') as lock:
        fcntl.flock(lock,fcntl.LOCK_EX|fcntl.LOCK_NB)
        if not (OUT/'summary.json').exists():asyncio.run(run())
