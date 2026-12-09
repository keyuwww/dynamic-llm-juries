"""SummEval small article-disjoint transfer of AutoCalibrate, arXiv Figures 5, 8, 11."""
import asyncio, json, random, re
from collections import defaultdict
from statistics import mean
from summeval_coherence import HERE, Engine, dump, ranks
from math import sqrt

OUT = HERE/'results/summeval_paper'
old = HERE/'results/summeval_coherence'
def metric(rows,scores):
    groups=defaultdict(list)
    for row,score in zip(rows,scores):
        groups[row['id']].append((row['gold'],score))
    def corr(a,b):
        a=[x-mean(a) for x in a]; b=[x-mean(b) for x in b]
        den=sqrt(sum(x*x for x in a)*sum(x*x for x in b))
        return sum(x*y for x,y in zip(a,b))/den if den else 0
    vals=[]
    for pairs in groups.values():
        x,y=zip(*pairs)
        sign=lambda k:(k>0)-(k<0)
        dx=[sign(v-x[j]) for i,v in enumerate(x) for j in range(i)]
        dy=[sign(v-y[j]) for i,v in enumerate(y) for j in range(i)]
        den=sqrt(sum(map(abs,dx))*sum(map(abs,dy)))
        vals.append((corr(ranks(x),ranks(y)), sum(a*b for a,b in zip(dx,dy))/den if den else 0))
    return list(map(mean,zip(*vals)))

def make_grader(engine,sample,templates):
    async def call(prompt,stage,seed=None):
        rec=await engine.call('9b',[{'role':'user','content':prompt}],{'phase':stage},seed=seed,max_tokens=20 if seed is None else 768)
        return rec['response']['outputs'][0]['text'].strip()
    async def grade(criteria,rows):
        async def one(r):
            p=templates['judge'].replace('[Article and Summary to be evaluated]',sample(r)).replace('[Calibrated criteria for evaluating this aspect]',criteria)
            raw=await call(p,'evaluate')
            m=re.match(r'^(?:(?:coherence\s+)?score(?:\s*\(1[-–]5\))?\s*[:=]\s*)?[\s*#]*(?:\[\[?)?([1-5](?:\.\d+)?)(?!\d)',raw,re.I)
            if not m:
                m=re.match(r'^coherence score \(([1-5])\)(?:\s*:|\s|$)',raw,re.I)
            if not m or float(m[1])>5:raise ValueError(repr(raw))
            return float(m[1])
        values=await asyncio.gather(*(one(r) for r in rows),return_exceptions=True)
        for v in values:
            if isinstance(v,BaseException):raise v
        return values
    return call,grade

async def main():
    rng=random.Random(746)
    data=json.loads((old/'split.json').read_text())
    articles=json.loads((OUT/'articles.json').read_text())
    cal=data['draft']
    test=data['test']
    assert not {r['id'] for r in cal}&{r['id'] for r in test}
    templates={k:(OUT/(k+'.txt')).read_text().replace('[Aspect]','coherence') for k in ['draft','refine','judge']}
    def sample(r):
        return 'Article: '+articles[r['id']]+'\nSummary: '+r['summary']
    def examples(idx,scores=None):
        return '\n\n'.join(sample(cal[i])+'\nExpert score: '+str(cal[i]['gold'])+
                            ('' if scores is None else '\nEvaluator score: '+str(scores[i])) for i in idx)
    engine=Engine(OUT,budget=3)
    await engine.init()
    call,grade=make_grader(engine,sample,templates)
    candidates=[]
    async def batch(ps,stage):
        rubrics=await asyncio.gather(*(call(p,stage,9000+len(candidates)+i) for i,p in enumerate(ps)))
        for rubric in rubrics:
            assert rubric
            pred=await grade(rubric,cal)
            candidates.append(dict(stage=stage,rubric=rubric,pred=pred,metric=metric(cal,pred)))
            dump(OUT/'candidates.json',candidates)
    ps=[]
    for n in [4,6,8,10,12]:
        for _ in range(4):
            p=templates['draft'].replace('[In-Context Few-Shot Samples]',examples(rng.sample(range(len(cal)),n)))
            ps.extend([p]*3)
    await batch(ps,'draft')
    parent=max(candidates,key=lambda x:x['metric'][0])
    wrong=sorted(range(len(cal)),key=lambda i:-abs(cal[i]['gold']-parent['pred'][i]))[:12]
    p=templates['refine'].replace('[Task]','news summarization').replace('[Source acronym (e.g. article)]','article').replace('[Target acronym (e.g. summary)]','summary').replace('[Previous Criteria Drafts]',parent['rubric'])
    ps=[]
    for n in [1,2,4]:
        for _ in range(4):
            ps.extend([p.replace('[In-Context Few-Shot Samples]',examples(rng.sample(wrong,n),parent['pred']))]*2)
    await batch(ps,'refine')
    winner=max(candidates,key=lambda x:x['metric'][0])
    dump(OUT/'frozen.json',winner)
    a,b=await asyncio.gather(grade('',test),grade(winner['rubric'],test))
    dump(OUT/'result.json',dict(test=test,base=a,selected=b,baseline_metrics=metric(test,a),selected_metrics=metric(test,b),cost=engine.spent,calls=engine.calls))
if __name__=='__main__':asyncio.run(main())
