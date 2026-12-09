"""Budget-matched guided evolution. Frozen before grading the shared test split."""
import asyncio,json,random
from summeval_paper import OUT as REFERENCE,old,Engine,dump,metric,make_grader
OUT=REFERENCE.parent/'summeval_guided'
INSTRUCTION='Improve the parent rubric for evaluating news-summary coherence on a scale of 1 to 5. Use the calibration examples to infer general checks and resolve disagreements. Preserve useful checks. Avoid example-specific details. Return only the complete revised rubric.'
async def main():
    rng=random.Random(746)
    split=json.loads((old/'split.json').read_text())
    cal,test=split['draft'],split['test']
    assert len(cal)==24 and len(test)==72 and not {x['id'] for x in cal}&{x['id'] for x in test}
    articles=json.loads((REFERENCE/'articles.json').read_text())
    def sample(r):
        return 'Article: '+articles[r['id']]+'\nSummary: '+r['summary']
    engine=Engine(OUT,budget=3)
    await engine.init()
    template=(REFERENCE/'judge.txt').read_text().replace('[Aspect]','coherence')
    call,grade=make_grader(engine,sample,{'judge':template})
    sizes=[n for n in [4,6,8,10,12] for _ in range(12)]+[n for n in [1,2,4] for _ in range(8)]
    rng.shuffle(sizes)
    candidates=[]
    for generation in range(3):
        parent=max(candidates,key=lambda x:x['metric'][0]) if candidates else None
        async def propose(i,indices):
            blocks=[]
            for j in indices:
                block=sample(cal[j])+'\nExpert score: '+str(cal[j]['gold'])
                if parent:block+='\nParent score: '+str(parent['pred'][j])
                blocks.append(block)
            prompt=INSTRUCTION+'\nParent rubric:\n'+(parent['rubric'] if parent else '')+'\nExamples:\n'+'\n\n'.join(blocks)
            rubric=await call(prompt,'mutation',9000+i)
            assert rubric
            return dict(id=i,parent=parent['id'] if parent else None,indices=indices,rubric=rubric)
        jobs=[]
        for i in range(generation*28,(generation+1)*28):
            n=sizes[i]
            if parent:
                order=sorted(range(24),key=lambda j:-abs(parent['pred'][j]-cal[j]['gold']))
                misses=(n+1)//2
                indices=rng.sample(order[:12],misses)+rng.sample(order[12:],n-misses)
            else:indices=rng.sample(range(24),n)
            jobs.append(propose(i,indices))
        children=await asyncio.gather(*jobs)
        for child in children:
            child['pred']=await grade(child['rubric'],cal)
            child['metric']=metric(cal,child['pred'])
            candidates.append(child)
            dump(OUT/'candidates.json',candidates)
    winner=max(candidates,key=lambda x:x['metric'][0])
    dump(OUT/'frozen.json',winner)
    selected=await grade(winner['rubric'],test)
    ref=json.loads((REFERENCE/'result.json').read_text())
    assert ref['test']==test
    dump(OUT/'result.json',dict(test=test,selected=selected,metrics=metric(test,selected),calls=engine.calls,cost=engine.spent))
if __name__=='__main__':asyncio.run(main())
