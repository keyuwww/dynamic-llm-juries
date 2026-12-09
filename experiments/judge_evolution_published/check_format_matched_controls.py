"""Small fresh 2x2 audit: same 8192 allowance and unchanged request controls."""
import asyncio
import fcntl
import hashlib
import json
import time
import fit_engine
import run_rewardbench_fit as r
import single_answer_search as s
import test_verdict_first_repair as first

BASE=r.OUT
OUT=BASE/'format_matched_control_v1'


class FreshCache(fit_engine.Cache):
    def import_originals(self):pass


class Engine(fit_engine.Engine):
    def __init__(self,*args):
        previous=fit_engine.Cache;fit_engine.Cache=FreshCache
        try:super().__init__(*args)
        finally:fit_engine.Cache=previous


async def main():
    OUT.mkdir(exist_ok=True);m=json.loads((BASE/'manifest.json').read_text())
    states={p.stem:json.loads(p.read_text()) for p in (BASE/'searches').glob('*.json')}
    frozen=json.loads((BASE/'global_freeze.json').read_text())
    assert frozen['searches']=={k:s.digest(v) for k,v in states.items()}
    grouped={}
    for x in m['items']:
        if x['bench']=='rewardbench_reasoning':grouped.setdefault(x['component'],[]).append(x)
    selected=[]
    for cat in ('math','code'):
        groups=[g for g,xs in grouped.items() if len(xs)==2 and {x['gold'] for x in xs}=={0,1} and all(x['category']==cat for x in xs)]
        groups.sort(key=lambda g:s.digest(['format-control-20261113',g]))
        for g in groups[:24]:selected.extend(grouped[g])
    assert len(selected)==96
    fold_of={k:f for f,fold in enumerate(m['folds']) for k in fold['parts']['test']}
    plan=dict(items=[x['key'] for x in selected],selection='24 hashed source-pair components per category, not selected on outcomes',
              max_tokens=8192,temperature=0,seed=0,source_freeze=frozen,
              interventions=['unchanged original and evolved prompts','same appended verdict-first format, original 8192 cap'],
              purpose='Fresh unchanged controls check endpoint drift; equal token caps check the previous confound',
              format=first.FORMAT,budget=5)
    p=OUT/'plan.json'
    if p.exists():assert json.loads(p.read_text())==plan
    else:s.dump(p,plan)
    engine=Engine(OUT,5);await engine.init()
    jobs=[]
    for x in selected:
        fold=fold_of[x['key']];run=f'rewardbench_reasoning__fold{fold}__guided_batch_4x3'
        for kind in ('original','evolved'):
            candidate=s.original(m) if kind=='original' else states[run]['frozen']
            old_run=f'rewardbench_reasoning__fold{fold}__baseline' if kind=='original' else run
            historical=json.loads(r.eval_path(old_run,candidate,'test',r.JUDGE).read_text())
            old=next(y for y in historical if y['item']==x['key'])
            for mode in ('unchanged','first'):
                c=candidate if mode=='unchanged' else first.compile_prompt(candidate)
                jobs.append((x,fold,kind,mode,c,old))
    async def one(x,fold,kind,mode,c,old):
        messages=s.messages(m,c,x)
        cfg=dict(model=s.MODEL_IDS[r.JUDGE],renderer=engine.clients[r.JUDGE].renderer_name,messages=messages,max_tokens=8192,temperature=0,seed=0)
        if mode=='unchanged':assert s.digest(cfg)==old['hash'],'Fresh unchanged control differs from historical request'
        call=await engine.call(r.JUDGE,messages,dict(phase='matched_format_audit',item=x['key'],kind=kind,mode=mode))
        text=call['response']['outputs'][0]['text'];parsed=s.parse_verdict(text) if mode=='unchanged' else first.parse_word(text)
        return dict(item=x['key'],component=x['component'],category=x['category'],gold=x['gold'],fold=fold,kind=kind,mode=mode,
                    **parsed,correct=parsed['valid'] and parsed['pred']==x['gold'],historical_correct=old['correct'],
                    historical_pred=old['pred'],hash=call['hash'],cost=call['cost'])
    s.dump(OUT/'status.json',dict(complete=False,started=time.time()))
    rows=await asyncio.gather(*(one(*j) for j in jobs));s.dump(OUT/'rows.json',rows)
    summary={}
    for kind in ('original','evolved'):
        for mode in ('unchanged','first'):
            xs=[x for x in rows if x['kind']==kind and x['mode']==mode]
            summary[kind+'/'+mode]=dict(score=r.metric(xs,'rewardbench_reasoning'),n=len(xs),invalid=sum(not x['valid'] for x in xs),
                agreement_with_historical=sum(x['pred']==x['historical_pred'] for x in xs)/len(xs),
                historical_score=sum(sum(x['historical_correct'] for x in xs if x['category']==cat and x['gold']==g)/sum(x['category']==cat and x['gold']==g for x in xs) for cat in ('math','code') for g in (0,1))/4)
    # Compare 8192 versus 384 verdict-first calls on exactly these same items.
    for kind in ('original','evolved'):
        prior={x['item']:x for f in range(5) for x in json.loads((first.OUT/'evaluations'/f'fold{f}__{kind}__verdict_first.json').read_text())}
        xs=[x for x in rows if x['kind']==kind and x['mode']=='first']
        summary[kind+'/first']['agreement_with_384']=sum(x['pred']==prior[x['item']]['pred'] for x in xs)/len(xs)
    s.dump(OUT/'summary.json',summary)
    assert not engine.saved.unresolved()
    s.dump(OUT/'status.json',dict(complete=True,new_calls=len(rows),cost=engine.spent,finished=time.time()))
    print(json.dumps(summary,indent=2),flush=True)


if __name__=='__main__':
    OUT.mkdir(exist_ok=True)
    with (OUT/'process.lock').open('a+') as lock:
        fcntl.flock(lock,fcntl.LOCK_EX|fcntl.LOCK_NB);asyncio.run(main())
