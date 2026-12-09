"""Sequential introduction of verified lessons; freeze all prefixes before test scoring."""
import asyncio
import fcntl
import sqlite3
from lesson_memory import OUT as PREVIOUS, MERGE, HERE, PRIOR, SOURCE, old, Engine, grade, SEEDS, ARMS, qid, cached, scored, propose, compare

OUT=HERE/'results/sequential_memory'
ORDER=('ordering','prime','transform')

async def run():
    scopes=old.read(MERGE/'design.json')['scopes']
    protocol=dict(order=ORDER,scopes=scopes,seeds=SEEDS,
                  acquisition='Change from preceding round on the newly introduced specialty.',
                  retention='Compare each specialty after introduction with its later scores, tracking paired fixes and losses.',
                  primary='Single terminal verdict including Markdown backticks. Also report unchanged strict parser.',
                  endpoint='Round three vs published on all programs; prior simultaneous notes as a paired comparator.')
    old.dump(OUT/'design.json',protocol)
    m=old.read(SOURCE)
    test=[dict(x,branch=False) for x in m['items'] if x['category']=='code' and qid(x) in scopes['all']]
    base={r['key']:r for r in old.read(MERGE/'concat_scores.json')}
    simultaneous={r['key']:r for r in old.read(PREVIOUS/'scores.json')}
    assert len(test)==320 and {x['key'] for x in test}==set(base)==set(simultaneous)
    assert not {x['component'] for x in test}&{x['component'] for x in m['items'] if x['category']=='code' and qid(x) in SEEDS.values()}
    engine=Engine(OUT,budget=2)
    for folder in (PRIOR,PREVIOUS):
        path=folder/'cache.sqlite'
        engine.sources.append((sqlite3.connect(f'file:{path}?mode=ro',uri=True),True,str(path)))
    engine.sem=asyncio.Semaphore(40)
    await engine.init()
    edits=old.read(MERGE/'round_1.json')['proposals']
    witnesses={'ordering':'A stable primary sort preserves a prior ordering within ties.', **{k:v['witness'] for k,v in ARMS.items()}}
    baseline=old.read(PRIOR/'design.json')['rubrics']['published']
    notes=[]
    states=[]
    for i,k in enumerate(ORDER,1):
        before=notes.copy()
        draft=await propose(engine,'Convert this verified training experience into at most ONE reusable Python judging note. Start with the situation in which the note applies; describe a concrete check or justified inference. Return plain text under 35 words, or SKIP if memory already covers it. Do not name the seed, copy examples, add new evaluation criteria, or restate other notes.',
                            dict(category=k,memory=before,initial_edit=edits[k],verified=witnesses[k],current_feedback=[]),f'add_{i}_{k}',7300+10*i+SEEDS[k])
        if draft.upper().strip(' .')!='SKIP' and len(draft.split())<=35 and draft not in notes and not any(s in draft for s in ('sort_array','decode_cyclic','factorize(')):
            notes.append(draft)
        assert notes[:len(before)]==before
        rubric=('[Lessons from previous judgments — use only when applicable]\n'+'\n'.join('- '+s for s in notes)+'\n\n'+baseline) if notes else baseline
        states.append(rubric)
        old.dump(OUT/f'round_{i}.json',dict(introduced=k,proposal=draft,accepted=len(notes)>len(before),memory=notes,rubric=rubric))
    print('Three prefixes frozen; notes:',len(notes),flush=True)
    results={}
    evaluated={}
    for i,rubric in enumerate(states,1):
        phase=f'round_{i}'
        if rubric not in evaluated:
            rows=await grade(engine,m,old,rubric,test,phase)
            logs=cached(engine.saved.db)
            for r in rows:
                r['edited']=scored(r,logs,phase)
            evaluated[rubric]=rows
        rows=evaluated[rubric]
        old.dump(OUT/(phase+'_scores.json'),rows)
        comparators={'published':(base,'baseline','base_strict'),'simultaneous':(simultaneous,'edited','correct')}
        for j in range(1,i):
            earlier={r['key']:r for r in evaluated[states[j-1]]}
            comparators[f'round_{j}']=(earlier,'edited','correct')
        results[phase]={}
        for name,(ref,field,strict) in comparators.items():
            paired=[dict(r,baseline=ref[r['key']][field],base_strict=ref[r['key']][strict]) for r in rows]
            results[phase][name]={k:compare([r for r in paired if qid(r) in ids]) for k,ids in scopes.items()}
        print(phase,results[phase]['published']['all'],flush=True)
    old.dump(OUT/'summary.json',dict(comparisons=results,cost=engine.spent))
if __name__=='__main__':
    OUT.mkdir(exist_ok=True)
    with (OUT/'lock').open('a') as lock:
        fcntl.flock(lock,fcntl.LOCK_EX|fcntl.LOCK_NB)
        if not (OUT/'summary.json').exists():asyncio.run(run())
