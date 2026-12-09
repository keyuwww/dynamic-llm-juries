"""Compare pooled and domain-specific rubric induction with a minimal shared wrapper."""
import asyncio
import json
from pathlib import Path
import random
import codecontests_comparison as c

OUT = Path(__file__).parent / 'results/empty_domain_search'
DOMAINS = ('math', 'greedy')
HEADER = 'Is this Python 3 submission correct for the stated programming problem?'
def save(name, value):
    dest = OUT / (name + '.json')
    temp = dest.with_suffix('.tmp')
    temp.write_text(json.dumps(value, indent=1, ensure_ascii=False))
    temp.replace(dest)
def domain(x):
    return next((d for d in DOMAINS if d in x['tags']), None)
def sample(pool,n,seed):
    ordered = list(pool)
    random.Random(seed).shuffle(ordered)
    seen=set();result=[]
    for r in ordered:
        if r['problem'] in seen:continue
        seen.add(r['problem']);result.append(r)
        if len(result)==n:break
    return result
def assemble(rows,judged):
    assert [(r['problem'],r['gold']) for r in rows]==[(r['problem'],r['gold']) for r in judged]
    return [dict(problem=r['problem'],submission=c.content(r),
                 official='accepted' if r['gold'] else 'rejected',
                 judge=j['text'],pred=j['pred'],gold=r['gold']) for r,j in zip(rows,judged)]
def public(r):
    return {k:r[k] for k in ('problem','submission','official')}
async def run():
    OUT.mkdir(exist_ok=True)
    c.TASK = HEADER
    parts={k:[x for x in v if domain(x)] for k,v in json.loads((c.ROOT/'direction_checked/split.json').read_text()).items()}
    ids=[{x['problem'] for x in v} for v in parts.values()]
    assert sum(map(len,ids))==len(set.union(*ids))
    save('design',dict(wrapper=HEADER,format=c.FORMAT,initial_rubric='',routing='math first; otherwise greedy; exclude other tags',split={k:[(x['problem'],x['gold'],domain(x)) for x in v] for k,v in parts.items()},selection='validation correct count, empty first on ties; same rule for all arms',optimizer='GPT-OSS 120B temperature 1; two draft slots and up to one refinement per search',judge='Qwen3.5-9B temperature 0'))
    e=c.Engine(OUT,budget=3);e.sem=asyncio.Semaphore(32);await e.init()
    screen=await c.judge(e,'',parts['screen'],'empty_screen')
    save('screen',screen)
    # Only train/refine/select rows are available to the optimizer and selection routines.
    train=assemble(parts['screen'],screen)
    candidates={}; frozen={}; audits={}; dev={}
    async def search(family,group,seed):
        key=family+'_'+group
        subset=lambda rows,k:[r for r,x in zip(rows,parts[k]) if group=='pooled' or domain(x)==group]
        data=subset(train,'screen');ref=subset(parts['refine'],'refine');val=subset(parts['select'],'select')
        rules={'empty':''};audit={};support={}
        async def verify(rule,evidence,seq):
            async def check(r):
                fact='The submission passed; the judge wrongly rejected it.' if r['gold'] else 'The submission failed; the judge wrongly accepted it.'
                raw=await c.generate(e,'Independently check whether the stated judging check addresses the actual mistake in the quoted judgment. The official outcome and direction in FACT are fixed. A shared topic alone is insufficient. Return JSON {"supported":true or false,"why":"brief explanation"}.',dict(fact=fact,rule=rule,example=r),seq+data.index(r))
                return dict(problem=r['problem'],**c.obj(raw))
            return await asyncio.gather(*(check(r) for r in evidence))
        for i,n in enumerate((4,12)):
            name=f'draft{i+1}'
            if family=='auto':
                evidence=sample(data,n,seed+i)
                rule=await c.generate(e,'Infer a complete standalone judging rubric (up to 100 words) from these contest-labeled examples. Start with an empty rubric. Give reusable criteria only.',[public(r) for r in evidence],seed+i)
                rules[name]=rule;audit[name]={'evidence':[r['problem'] for r in evidence]}
            else:
                # Two same-direction batches; prioritize available distinct errors over rare directions.
                counts={g:len({r['problem'] for r in data if r['gold']==g and r['pred']==1-g}) for g in (0,1)}
                viable=sorted((g for g in counts if counts[g]>=3),key=lambda g:-counts[g])
                if not viable:continue
                g=viable[i%len(viable)]
                evidence=sample([r for r in data if r['gold']==g and r['pred']==1-g],n,seed+i)
                fact='Every submission passed, but the judge wrongly rejected it.' if g else 'Every submission failed, but the judge wrongly accepted it.'
                raw=await c.generate(e,fact+' Start with an empty rubric. Diagnose one shared mistake in the judges’ explanations. Write a reusable conditional judging check (up to 100 words). Cite at least three distinct problem names from the packet or abstain. JSON {"rubric":"", "problems":[]}.',evidence,seed+i)
                proposal=c.obj(raw); rule=proposal.get('rubric','')
                cited=[r for r in evidence if r['problem'] in proposal.get('problems',[])]
                polarity=await c.generate(e,'Which error does this rule aim to prevent? Return only FALSE_REJECTION, FALSE_ACCEPTANCE or UNCLEAR.',rule,seed+40+i) if rule and len(cited)>=3 else ''
                checks=await verify(rule,cited,seed+100*i+1000) if polarity==('FALSE_REJECTION' if g else 'FALSE_ACCEPTANCE') else []
                audit[name]=dict(proposal=proposal,polarity=polarity,checks=checks,evidence=[r['problem'] for r in evidence])
                if sum(v.get('supported') is True for v in checks)>=3:rules[name]=rule;support[name]=cited
        drafts=[k for k in rules if k!='empty']
        if drafts:
            refresults=await asyncio.gather(*(c.judge(e,rules[k],ref,key+'_refine') for k in drafts))
            ix=max(range(len(drafts)),key=lambda j:c.score(refresults[j]));parent=drafts[ix]
            bad=sample([r for r in assemble(ref,refresults[ix]) if r['pred'] is not None and r['pred']!=r['gold']],4,seed+12)
            if bad:
                updated=await c.generate(e,'Refine the entire rubric in up to 100 words from disagreements. Preserve its intended scope. Return only the reusable rubric.',dict(parent=rules[parent],evidence=bad),seed+21)
                checks=await verify(updated,support[parent],seed+1600) if family=='ours' else []
                audit['refined']=dict(parent=parent,checks=checks)
                if family=='auto' or sum(v.get('supported') is True for v in checks)>=3:rules['refined']=updated
        scores=dict(zip(rules,await asyncio.gather(*(c.judge(e,r,val,key+'_validate') for r in rules.values()))))
        chosen=max(rules,key=lambda k:c.score(scores[k]))
        candidates[key]=rules;frozen[key]=chosen;audits[key]=audit;dev[key]={k:c.score(v) for k,v in scores.items()}
    jobs=[('auto','pooled',8800),('auto','math',11800),('auto','greedy',14800),('ours','math',17800),('ours','greedy',20800)]
    await asyncio.gather(*(search(*job) for job in jobs))
    save('freeze',frozen);save('prompts',candidates);save('audit',audits);save('validation',dev)
    async def test(arm):
        async def score_domain(d):
            key='auto_pooled' if arm=='auto_pooled' else arm+'_'+d
            xs=[x for x in parts['test'] if domain(x)==d]
            return await c.judge(e,candidates[key][frozen[key]],xs,'test_'+key)
        blocks=await asyncio.gather(*(score_domain(d) for d in DOMAINS))
        index={(r['problem'],r['gold']):r for block in blocks for r in block}
        return [index[r['problem'],r['gold']] for r in parts['test']]
    arms=['auto_pooled','auto','ours']
    held=dict(zip(arms,await asyncio.gather(*(test(a) for a in arms)))); held['empty']=await c.judge(e,'',parts['test'],'empty_test')
    save('heldout',held)
    summary={};compare={}
    for d in (*DOMAINS,'all'):
        rs={k:[r for r,x in zip(v,parts['test']) if d=='all' or domain(x)==d] for k,v in held.items()}
        summary[d]={k:dict(correct=c.score(v),n=len(v),invalid=sum(r['pred'] is None for r in v)) for k,v in rs.items()}
        compare[d]={k:c.paired(rs[k],rs['ours']) for k in ('auto','auto_pooled','empty')}
    save('summary',dict(result=summary,ours_minus=compare,cost=e.spent,calls=e.calls));print(summary,flush=True)
if __name__=='__main__':asyncio.run(run())
