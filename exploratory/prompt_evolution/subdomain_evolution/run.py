"""E7: a single grouped split, four frozen proposals per arm and subdomain."""
import asyncio
import csv
import fcntl
import json
import random
import sqlite3
import sys
import zlib
from collections import defaultdict
from pathlib import Path

HERE=Path(__file__).resolve().parent
ROOT=HERE.parents[1]
sys.path.insert(0,str(HERE.parent/'judge_initialization_evolution'))
import run as old
from engine import Engine
from final_verdict_parser import parse_final_verdict
import single_answer_search as s

BASE=HERE.parent/'judge_evolution_published/results/train_fit_rewardbench_v2'
OPERATOR_FOLLOWUP='--operator' in sys.argv
OUT=HERE/'results'/('operator_followup' if OPERATOR_FOLLOWUP else 'v1')
SYSTEM="""Improve the supplied rubric for a single-answer correctness judge using the labeled training mistakes.
Infer general checks useful on future questions. Target only substantive correctness within the stated input domain.
Do not copy examples, numbers, task names, answers, or observed verdicts. The judge cannot run tools.
Return JSON only: {"checks":["short imperative instruction", "..."]} with one to five checks.
Do not include a verdict, introductory text, or formatting instructions."""
read=old.read
dump=old.dump

def prepare():
    m=read(BASE/'manifest.json')
    items={x['key']:x for x in m['items'] if x['bench']=='rewardbench_reasoning'}
    with (BASE/'category_breakdown/heldout_items.csv').open() as f: rows=list(csv.DictReader(f))
    with (BASE/'analysis_first_parser_repair_v1/predictions.csv').open() as f:
        hashes={r['item']:r['source_hash'] for r in csv.DictReader(f) if r['item'] in items and r['condition']=='baseline/qwen3.5-9b'}
    rng=random.Random(20261115)
    groups=defaultdict(lambda:defaultdict(list))
    component_parts={}
    for r in rows:
        name=r['subject'] or r['bug_type']
        x=items[r['item']]
        assert x['component']==r['component'] and x['gold']==int(r['gold'])
        x.update(name=name,base=int(r['original']),baseline_hash=hashes[r['item']])
        groups[name][x['component']].append(x['key'])
    # Allocate whole linked components together even if a group crosses labels.
    for name in sorted(groups,key=lambda k:len(groups[k])):
        gs=sorted(groups[name]);rng.shuffle(gs)
        targets={'test':max(2,round(.30*len(gs))),'dev':max(2,min(8,round(.20*len(gs))))}
        for part,n in targets.items():
            needed=n-sum(component_parts.get(g)==part for g in gs)
            unallocated=[g for g in gs if g not in component_parts]
            for g in unallocated[:max(0,needed)]:component_parts[g]=part
        for g in gs:component_parts.setdefault(g,'train')
    splits={}; plans={}
    def partition(keys,part):return [k for k in keys if component_parts[items[k]['component']]==part]
    def choose(pool, used, preferred=None):
        options=[k for k in pool if items[k]['component'] not in used]
        matches=[k for k in options if items[k]['gold']==preferred]
        return rng.choice(matches or options) if options else None
    for name,gs in sorted(groups.items()):
        keys=sorted(k for g in gs.values() for k in g)
        splits[name]={part:partition(keys,part) for part in ['train','dev','test']}
        assert all(splits[name].values())
    for name,parts in splits.items():
        domain=items[parts['train'][0]]['category']
        pool=[k for k in items if items[k]['category']==domain and component_parts[items[k]['component']]=='train' and not items[k]['base']]
        errors=[k for k in parts['train'] if not items[k]['base']]
        packets={}
        for arm in ['targeted','random']:
            used=set();picked=[]
            labels=[None]*4 if arm=='targeted' else [items[k]['gold'] for k in packets['targeted']]
            for label in labels:
                k=choose(errors if arm=='targeted' else pool,used,label)
                if k is None:break
                picked.append(k);used.add(items[k]['component'])
            packets[arm]=picked
        assert len(packets['targeted'])==len(packets['random'])
        # Transfer panel: 1 distinct held-out question per other same-domain category.
        cross=[]
        for other,v in splits.items():
            if other!=name and items[v['test'][0]]['category']==domain:
                q=rng.choice(sorted({items[k]['qid'] for k in v['test']}))
                cross.extend(k for k in v['test'] if items[k]['qid']==q)
        plans[name]=dict(packets=packets,transfer=cross)
    assert set(items)=={k for parts in splits.values() for keys in parts.values() for k in keys}
    return m,items,splits,plans

def accuracy(rows):
    assert rows and sum(r['gold'] for r in rows)*2==len(rows)
    return sum(r['correct'] for r in rows)/len(rows)

async def main():
    OUT.mkdir(parents=True,exist_ok=True)
    lock=(OUT/'lock').open('a');fcntl.flock(lock,fcntl.LOCK_EX|fcntl.LOCK_NB)
    m,items,splits,plans=prepare()
    if OPERATOR_FOLLOWUP:
        # Swap only non-test partitions; keep the identical frozen target and transfer tests.
        name='operator misuse'
        all_train=[k for n,parts in splits.items() if n!=name for k in parts['train'] if items[k]['category']=='code']
        parts=splits[name].copy()
        parts['train'],parts['dev']=parts['dev'],parts['train']
        rng=random.Random(29115)
        used=set()
        target=[]
        for k in sorted(parts['train']):
            if not items[k]['base'] and items[k]['component'] not in used:
                target.append(k);used.add(items[k]['component'])
        assert 1<=len(target)<=4
        pool=all_train+parts['train']; controls=[]; used=set()
        for k in target:
            options=[j for j in sorted(pool) if not items[j]['base'] and items[j]['gold']==items[k]['gold'] and items[j]['component'] not in used]
            chosen=rng.choice(options);controls.append(chosen);used.add(items[chosen]['component'])
        forbidden={items[k]['component'] for k in parts['dev']+parts['test']+plans[name]['transfer']}
        assert not forbidden & {items[k]['component'] for k in target+controls}
        splits={name:parts}
        plans={name:dict(packets=dict(targeted=target,random=controls),transfer=plans[name]['transfer'])}
    root=s.original(m)['turn1']
    manifest=dict(seed=20261115,split=splits,plan=plans,original=root,optimizer=SYSTEM,proposals=4,rounds=1,
                  selection='Highest dev accuracy, ties prefer original then lowest proposal index',optimizer_temperature=1,judge_temperature=0)
    path=OUT/'manifest.json'
    if path.exists():assert read(path)==manifest
    else:dump(path,manifest)
    engine=Engine(OUT,budget=1 if OPERATOR_FOLLOWUP else 7.9)
    await engine.init()
    db=sqlite3.connect(f'file:{BASE}/cache.sqlite?mode=ro',uri=True)
    def raw(k):
        h=items[k]['baseline_hash']
        record=json.loads(zlib.decompress(db.execute('select payload from calls where hash=?',(h,)).fetchone()[0]))
        return record['response']['outputs'][0]['text']
    async def grade(criteria,keys):
        async def one(k):
            x=items[k]
            if criteria==root:
                return dict(key=k,gold=x['gold'],correct=x['base'],hash=x['baseline_hash'])
            c=s.original(m);c['turn1']=criteria
            rec=await engine.call('9b',s.messages(m,c,x),dict(phase='grade',item=k))
            verdict=parse_final_verdict(rec['response']['outputs'][0]['text'])
            return dict(key=k,gold=x['gold'],correct=int(verdict['valid'] and verdict['pred']==x['gold']),valid=verdict['valid'],hash=rec['hash'])
        return await asyncio.gather(*(one(k) for k in keys))
    async def arm(name,typ):
        slug=name.replace(' ','_').replace('&','and')+'_'+typ
        plan=plans[name];parts=splits[name]
        keys=plan['packets'][typ]
        evidence=[]
        for k in keys:
            x=items[k];text=raw(k)
            pv=parse_final_verdict(text)
            assert not (pv['valid'] and pv['pred']==x['gold'])
            evidence.append(dict(conversation=x['conv'],gold_correct=bool(x['gold']),judge_analysis=text[-3500:]))
        async def proposal(i):
            rec=await engine.call('optimizer',[dict(role='system',content=SYSTEM),dict(role='user',content=json.dumps(dict(parent=root,domain=items[parts['dev'][0]]['category'],mistakes=evidence)))],dict(phase='edit',study=slug,proposal=i),seed=7100+i,max_tokens=4096)
            text=rec['response']['outputs'][0]['text'].strip()
            if text.startswith('```'):text=text.strip('`').removeprefix('json').strip()
            try:
                checks=json.loads(text)['checks']
                if not isinstance(checks,list) or not 1<=len(checks)<=5 or any(not isinstance(z,str) or not 1<=len(z)<=500 or '[[' in z for z in checks):raise ValueError()
            except (ValueError,KeyError,TypeError):return None
            return 'Judge whether the answer satisfies the problem specification.\n'+'\n'.join('- '+z for z in checks)+'\nGive your analysis, then end with exactly one final verdict: [[Correct]] or [[Incorrect]].'
        candidates=[root]+list(await asyncio.gather(*(proposal(i) for i in range(4))))
        evaluations=[await grade(c,parts['dev']) if c else [] for c in candidates]
        scores=[accuracy(v) if v else -1 for v in evaluations]
        assert max(scores[1:])>=0
        idx=scores.index(max(scores))
        result=dict(name=name,arm=typ,candidates=candidates,evaluations=evaluations,dev_scores=scores,winner=idx,feedback=keys)
        dump(OUT/(slug+'_frozen.json'),result)
        return slug,result
    # All decisions freeze before any new held-out calls.
    jobs=[(n,t) for n in splits for t in ('targeted','random')]
    frozen=await asyncio.gather(*(arm(n,t) for n,t in jobs))
    dump(OUT/'freeze.json',{slug:v['winner'] for slug,v in frozen})
    async def test(slug,v):
        n=v['name'];c=v['candidates'][v['winner']]
        result={'subdomain':n,'arm':v['arm'],'feedback':len(v['feedback']),'winner':v['winner']}
        for part,keys in [('test',splits[n]['test']),('transfer',plans[n]['transfer'])]:
            rows=await grade(c,keys);dump(OUT/(slug+'_'+part+'.json'),rows)
            result[part]=accuracy(rows);result[part+'_base']=sum(items[k]['base'] for k in keys)/len(keys);result[part+'_n']=len(keys)
        return result
    summary=await asyncio.gather(*(test(slug,v) for slug,v in frozen))
    dump(OUT/'summary.json',dict(rows=summary,cost=engine.spent))
    print('Completed',len(summary),'arms',engine.spent,flush=True)

if __name__=='__main__':
    if '--check' in sys.argv:
        m,it,sp,pl=prepare()
        print([(n,len(pl[n]['packets']['targeted']),len(v['dev'])//2,len(v['test'])//2) for n,v in sp.items()])
    else:asyncio.run(main())
