"""E10 frozen strategy sweep. All monetary dispatches share one exact-request cache."""
import asyncio
import csv
import fcntl
import hashlib
import json
import random
import re
import sys
import time
from collections import defaultdict
from datetime import datetime, timezone
from itertools import combinations
from pathlib import Path
from statistics import mean

import numpy as np
from scipy.stats import rankdata

HERE=Path(__file__).resolve().parent
sys.path[:0]=[str(HERE.parent/n) for n in ('judge_initialization_evolution','judge_evolution_published')]
from engine import Engine

OUT=HERE/'results'
OUT.mkdir(exist_ok=True)
DEADLINE=datetime(2026,11,16,11,30,tzinfo=timezone.utc).timestamp()
REF=HERE.parent/'python_calibration_pilots/results/summeval_paper'
ASPECT={'newsroom':'relevance','summeval':'coherence','qags':'factual consistency'}
ARMS=('auto','guided','unpaired','contrast')
def save(path,data):
    tmp=path.with_suffix('.tmp')
    tmp.write_text(json.dumps(data,ensure_ascii=False));tmp.replace(path)
def load(path):return json.loads(path.read_text())
def norm(s):return re.sub(r'\W','',s.casefold())
def digest(x):return hashlib.sha256(x.encode()).hexdigest()
def prepare():
    paths=[Path('/private/tmp/e10-newsroom.csv'),Path('/private/tmp/geval-summeval.json'),Path('/private/tmp/e8-qags-cnndm.jsonl')]
    data={n:defaultdict(list) for n in ASPECT}
    votes=defaultdict(list)
    for r in csv.DictReader(paths[0].open()):
        votes[(r['ArticleID'],r['System'],r['ArticleText'],r['SystemSummary'])].append(int(r['RelevanceRating']))
    def add(n,d,system,article,summary,gold):
        data[n][d].append(dict(id=d,system=system,article=article,summary=summary,gold=gold))
    for (d,sy,a,s),v in sorted(votes.items()):add('newsroom',d,sy,a,s,mean(v))
    for r in load(paths[1]):
        if r['system_id'] in ['M0','M5','M11','M23']:add('summeval',r['doc_id'],r['system_id'],r['source'],r['system_output'],r['scores']['coherence'])
    for j,line in enumerate(paths[2].read_text().splitlines()):
        r=json.loads(line);ss=r['summary_sentences']
        votes=[[b['response'] for b in a['responses']] for a in ss]
        assert all(len(v)==3 and set(v)<={'yes','no'} for v in votes)
        add('qags',str(j),'original',r['article'],' '.join(a['sentence'] for a in ss),1+4*mean(v.count('yes')>=2 for v in votes))
    keep={};plans={};seen_text=set();seen_article=set()
    for n,groups in data.items():
        keep[n]={}
        for d,rows in sorted(groups.items()):
            rows=sorted(rows,key=lambda x:x['system'])
            random.Random('816'+d).shuffle(rows)
            a=norm(rows[0]['article'])
            if a in seen_article:continue
            ok=[];texts=set()
            for x in rows:
                t=norm(x['summary'])
                if not t or t in seen_text or t in texts:continue
                ok.append(x);texts.add(t)
                if len(ok)==(1 if n=='qags' else 4):break
            if len(ok)!=(1 if n=='qags' else 4):continue
            seen_article.add(a);seen_text.update(texts);keep[n][d]=ok
        ids=sorted(keep[n]);random.Random(816).shuffle(ids)
        for fold in range(3):
            test=ids[fold::3]; pool=[d for d in ids if d not in test];random.Random(225+fold).shuffle(pool)
            k=24 if n=='qags' else 8
            plan=dict(train=pool[:k],dev=pool[k:2*k],test=test)
            assert len(plan['dev'])==k and len(set(sum(plan.values(),[])))==sum(map(len,plan.values()))
            plans[f'{n}-{fold}']=plan
    return dict(data=keep,plans=plans,source_sha256={p.name:hashlib.sha256(p.read_bytes()).hexdigest() for p in paths})
def corr(a,b):
    a=rankdata(a);b=rankdata(b)
    return float(np.corrcoef(a,b)[0,1]) if np.ptp(a) and np.ptp(b) else 0.
def metric(n,rs,p):
    if n=='qags':return corr([x['gold'] for x in rs],p)
    return mean(corr([x['gold'] for x in rs[i:i+4]],p[i:i+4]) for i in range(0,len(rs),4))
def sample(x):return 'Article: '+x['article']+'\nSummary: '+x['summary']
def render_examples(rows,pred=None):
    return '\n\n'.join(sample(x)+f"\nHuman score: {x['gold']:.2f}"+('' if pred is None else f'\nJudge score: {pred[i]}') for i,x in enumerate(rows))
def packet(rows,n,seed):
    rng=random.Random(seed); pairs=[]
    eligible=[(i,j) for i,j in combinations(range(len(rows)),2) if (n=='qags' or rows[i]['id']==rows[j]['id']) and rows[i]['gold']!=rows[j]['gold']]
    rng.shuffle(eligible);used=set()
    for i,j in eligible:
        if i in used or j in used:continue
        if rng.randrange(2):i,j=j,i
        pairs.append((i,j));used.update((i,j))
        if len(pairs)==3:break
    assert pairs
    return pairs
def parse(text):
    # Judge templates repeat the scale in the heading, then give the actual score.
    pattern=r'^(?:(?:[\w -]{0,35}score|rating)\s*(?:\(\s*1\s*[-–]\s*5\s*\))?\s*[:=]\s*)?[\s*#\[]*([1-5](?:\.\d+)?)(?![\d.])'
    m=re.match(pattern,text.strip(),re.I)
    return float(m[1]) if m and float(m[1])<=5 else None


async def run():
    manifest_path=OUT/'manifest.json'
    if not manifest_path.exists():save(manifest_path,prepare())
    m=load(manifest_path)
    for slug,plan in m['plans'].items():
        n,fold=slug.split('-')
        assert all(packet(sum((m['data'][n][d] for d in plan['train']),[]),n,i) for i in range(12))
    if '--check' in sys.argv:
        print({n:len(v) for n,v in m['data'].items()});return
    engine=Engine(OUT,budget=19.90)
    await engine.init()
    templates={k:(REF/(k+'.txt')).read_text() for k in ('draft','refine','judge')}
    async def call(prompt,phase,seed,cap):
        if time.time()>DEADLINE-90:raise RuntimeError('Time cap')
        r=await engine.call('9b',[dict(role='user',content=prompt)],dict(phase=phase),seed=seed,max_tokens=cap)
        return r['response']['outputs'][0]['text'].strip()
    async def study(slug,testing=False):
        n,fold=slug.split('-');fold=int(fold);base_seed=1100+fold*100
        directory=OUT/slug;directory.mkdir(exist_ok=True);frozen=directory/'freeze.json'
        if (directory/'test.json').exists() or (not testing and frozen.exists()):return
        rows={part:sum((m['data'][n][d] for d in ids),[]) for part,ids in m['plans'][slug].items()}
        aspect=ASPECT[n];template={k:v.replace('[Aspect]',aspect) for k,v in templates.items()}
        async def grade(rubric,part):
            async def one(x):
                prompt=template['judge'].replace('[Calibrated criteria for evaluating this aspect]',rubric).replace('[Article and Summary to be evaluated]',sample(x))
                raw=await call(prompt,slug+'-'+part,None,32);return parse(raw)
            values=await asyncio.gather(*(one(x) for x in rows[part]))
            if len(values)>=8 and all(v is None for v in values):raise RuntimeError('No parseable scores in panel; inspect cached responses.')
            return dict(pred=[3 if v is None else v for v in values],invalid=[i for i,v in enumerate(values) if v is None])
        if testing:
            f=load(frozen);out={}
            for a in ('neutral','geval',*ARMS):
                out[a]=await grade(f['prompts'][a],'test')
            save(directory/'test.json',out);return
        tr=rows['train'];dev=rows['dev']
        neutral=await grade('','dev')
        threshold=metric(n,dev,neutral['pred'])
        fixed=await call(f'Generate evaluation steps for judging the {aspect} of a news summary given its source on a 1 to 5 scale. Provide only a short reusable checklist.',slug+'-geval',1100,768)
        prompts=dict(neutral='',geval=fixed);selected={};best={}
        for arm in ARMS:
            records=[];parent=None;parent_scores=None
            for i in range(12):
                refine=(arm=='auto' and i>=8) or (arm=='guided' and i>=4)
                if (arm=='auto' and i==8) or (arm=='guided' and i in (4,8)):
                    parent=max(records,key=lambda z:z['score'])
                    parent_scores=(await grade(parent['rubric'],'train'))['pred']
                rng=random.Random(base_seed+i);idx=rng.sample(range(len(tr)),6)
                if arm in ('contrast','unpaired'):
                    pairs=packet(tr,n,base_seed+i)
                    idx=[j for pair in pairs for j in pair];rng.shuffle(idx)
                    if arm=='contrast':
                        parts=[]
                        for a,b in pairs:
                            parts.append('Pair:\n'+render_examples([tr[a],tr[b]]))
                        examples='\n\n'.join(parts)
                        instruction='Infer what distinguishes higher and lower human ratings in each pair. Convert those distinctions into observable checks and 1–5 scoring anchors.'
                    else:
                        examples=render_examples([tr[j] for j in idx])
                        instruction='Infer observable checks and 1–5 scoring anchors from the human ratings.'
                    prompt=f'Draft a concise general rubric for {aspect} of news summaries. {instruction} Omit example-specific details. Return only the rubric.\n'+examples
                elif refine:
                    order=sorted(range(len(tr)),key=lambda j:-abs(tr[j]['gold']-parent_scores[j]))
                    half=len(order)//2
                    idx=rng.sample(order[:half],4) if arm=='auto' else rng.sample(order[:half],3)+rng.sample(order[half:],3)
                    examples=render_examples([tr[j] for j in idx],[parent_scores[j] for j in idx])
                    if arm=='auto':
                        prompt=template['refine'].replace('[Task]','news summarization').replace('[Source acronym (e.g. article)]','article').replace('[Target acronym (e.g. summary)]','summary').replace('[Previous Criteria Drafts]',parent['rubric']).replace('[In-Context Few-Shot Samples]',examples)
                    else:prompt=f'Revise the rubric for {aspect}. Resolve human-score disagreements while preserving successful checks. Return only the general rubric.\n'+parent['rubric']+'\n'+examples
                else:prompt=template['draft'].replace('[In-Context Few-Shot Samples]',render_examples([tr[j] for j in idx]))
                rubric=await call(prompt,slug+'-'+arm,base_seed+i,768)
                eligible=bool(rubric.strip())
                result=await grade(rubric,'dev') if eligible else dict(pred=[],invalid=[])
                score=metric(n,dev,result['pred']) if eligible else -2
                records.append(dict(i=i,indices=idx,parent=None if not refine else parent['i'],rubric=rubric,eligible=eligible,score=score,**result))
                save(directory/(arm+'.json'),records)
            winner=max(records,key=lambda z:z['score'])
            prompts[arm]=winner['rubric'];best[arm]=winner['i'];selected[arm]=arm if winner['score']>threshold else 'neutral'
        save(frozen,dict(prompts=prompts,selected=selected,best=best,neutral_dev=neutral,threshold=threshold))
        print('Frozen',slug,engine.spent,flush=True)
    # All nine policies freeze before the first test labels are scored.
    for n in ASPECT:await asyncio.gather(*(study(f'{n}-{f}') for f in range(3)))
    for slug in m['plans']:await study(slug,True)
    save(OUT/'completion.json',dict(calls=engine.calls,cost=engine.spent,finished=time.time()))
if __name__=='__main__':
    lock=(OUT/'lock').open('a');fcntl.flock(lock,fcntl.LOCK_EX|fcntl.LOCK_NB)
    asyncio.run(asyncio.wait_for(run(),max(1,DEADLINE-time.time())))
