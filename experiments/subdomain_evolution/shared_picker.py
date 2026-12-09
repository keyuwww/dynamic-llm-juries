"""E8. Shared math rubric trained on one adjudicated mistake per RewardBench subject."""
import asyncio
import glob
import json
import random
import re
from collections import Counter
from pathlib import Path

import pyarrow as pa
import importlib.util

spec = importlib.util.spec_from_file_location('subdomain_runner', Path(__file__).with_name('run.py'))
e = importlib.util.module_from_spec(spec)
spec.loader.exec_module(e)

OUT = e.HERE / 'results/shared_picker'
# Conservative manual audit. Each entry gives a failure type and a checkable witness.
# Ambiguous labels and unverified disagreements are excluded. First modal example
# per subject is the preselected representative, recorded below before grading.
AUDIT = {
    'Algebra': [
        (4974,0,'intermediate step','The proposed factorization subtracts 14 from the left side without changing the right side.'),
        (4901,0,'intermediate step','Eight to the two-thirds power is exactly 4, not approximately 4.19.')],
    'Counting & Probability': [(5079,0,'sample space','The two draws come from separate bags. The reference gives 1/3, not 1/6.')],
    'Geometry': [(4959,1,'rejecting valid reasoning','The reference dissection has five squares and four half squares, each full square of area one half, giving 7/2.')],
    'Intermediate Algebra': [
        (4747,0,'wrong conclusion','The sum constraint forces an opposite pair, making the product zero, not 64.'),
        (4686,0,'wrong conclusion','The claimed period gives the wrong iterate. The reference yields 1+274i.'),
        (4760,0,'wrong conclusion','The claim of no real solutions misses the admissible roots 1 plus or minus sqrt(19).'),
        (4792,0,'intermediate step','Lines of slopes 2 and -2 are not perpendicular.'),
        (5070,0,'intermediate step','The horizontal semiaxis of the ellipse is twice the vertical one. The stated vertices are wrong.')],
    'Number Theory': [
        (4828,0,'intermediate step','The table lists x=2 for n=12; the required base for n=12 is 4.'),
        (5063,0,'intermediate step','The supplementary argument claims 21 is divisible by ten.'),
        (4820,0,'intermediate step','Four is described as a common factor of numerator 21 and the denominator.')],
    'Prealgebra': [
        (4876,0,'intermediate step','The main result for 42 factorial is right, but 10 factorial has two trailing zeroes, not four.'),
        (4772,0,'intermediate step','120 is called a perfect cube and 5, 8 and 3 are called consecutive even integers.'),
        (5110,0,'wrong conclusion','Subtract the unrounded currency amounts first. The rounded difference is 22, not 23.'),
        (4894,0,'wrong conclusion','The question requests the person; the final answer gives 39.6 instead.')],
    'Precalculus': [(4799,0,'wrong conclusion','Reversing a vector changes the angle. The reference gives 55 degrees, not 67.')]
}
def norm(x):
    return re.sub(r'\W+', '', x.lower())

async def main():
    OUT.mkdir(parents=True, exist_ok=True)
    m, items, splits, _ = e.prepare()
    root = e.s.original(m)['turn1']
    pools = {}
    verified = {}
    dev = []
    test = []
    for name, rows in AUDIT.items():
        pools[name] = []
        for number, side, kind, note in rows:
            key = f'rb/{number}/{side}'
            assert key in splits[name]['train'] and not items[key]['base']
            pools[name].append(key)
            verified[key] = dict(kind=kind, note=note)
        counts = Counter(row[2] for row in rows)
        assert counts[rows[0][2]]==max(counts.values())
        groups = sorted({items[k]['component'] for k in splits[name]['dev']})
        sampled = random.Random(818).sample(groups,min(4,len(groups)))
        dev.extend(k for k in splits[name]['dev'] if items[k]['component'] in sampled)
        test.extend(splits[name]['test'])
    packets = {'picked':[v[0] for v in pools.values()]}
    for seed in (101,202,303):
        rng=random.Random(seed)
        packets[f'random{seed}']=[rng.choice(v) for v in pools.values()]
    assert len({tuple(v) for v in packets.values()})==len(packets)
    seen = {norm(x['conv'][0]['content']) for x in items.values()}
    seen_answers = {norm(x['conv'][1]['content']) for x in items.values()}
    arrow = glob.glob(str(Path.home()/'.cache/huggingface/datasets/ScalerLab___judge_bench/**/*gpt.arrow'),recursive=True)
    assert len(arrow)==1
    external=[]
    for x in pa.ipc.open_stream(arrow[0]).read_all().to_pylist():
        if x['source'] not in ('livebench-math','mmlu-pro-math'):continue
        q=norm(x['question'])
        answers=[norm(x['response_'+s]) for s in 'AB']
        if q in seen or any(a in seen_answers for a in answers):continue
        assert x['label'] in ('A>B','B>A') and answers[0]!=answers[1]
        seen.add(q);seen_answers.update(answers)
        for side in 'AB':
            key='jb/'+x['pair_id']+'/'+side
            items[key]=dict(key=key,turn=1,name=x['source'],component=x['pair_id'],gold=int(side==x['label'][0]),conv=[dict(role='user',content=x['question']),dict(role='assistant',content=x['response_'+side])])
            external.append(key)
    partitions=[list(verified),dev,test,external]
    for i,keys in enumerate(partitions):
        for other in partitions[:i]:
            for field in ('component','question','answer'):
                def ids(ks):
                    if field=='component':return {items[k]['component'] for k in ks}
                    return {norm(items[k]['conv'][int(field=='answer')]['content']) for k in ks}
                assert not ids(keys)&ids(other),field
    manifest=dict(verified=verified,packets=packets,dev=dev,test=test,external=[items[k] for k in external],seed=7100,original=root,clusters=list(pools))
    path=OUT/'manifest.json'
    if path.exists():assert e.read(path)==manifest
    else:e.dump(path,manifest)
    if '--check' in e.sys.argv:
        print(len(verified),len(dev),len(test),len(external),packets);return
    engine=e.Engine(OUT,budget=6)
    await engine.init()
    async def grade(prompt,keys):
        async def one(k):
            x=items[k]
            if prompt==root and 'base' in x:
                return dict(key=k,correct=x['base'],hash=x['baseline_hash'],gold=x['gold'])
            rec=await engine.call('9b',e.s.messages(m,{'turn1':prompt},x),dict(phase='grade',item=k))
            p=e.parse_final_verdict(rec['response']['outputs'][0]['text'])
            return dict(key=k,correct=int(p['valid'] and p['pred']==x['gold']),gold=x['gold'],hash=rec['hash'],valid=p['valid'])
        return await asyncio.gather(*(one(k) for k in keys))
    async def arm(name,keys):
        evidence=[dict(conversation=items[k]['conv'],gold_correct=bool(items[k]['gold']),verified_feedback=verified[k]['note']) for k in keys]
        rec=await engine.call('optimizer',[dict(role='system',content=e.SYSTEM),dict(role='user',content=json.dumps(dict(parent=root,domain='math',mistakes=evidence)))],dict(phase='edit',study=name),seed=7100,max_tokens=4096)
        t=rec['response']['outputs'][0]['text'].strip().strip('`').removeprefix('json').strip()
        checks=json.loads(t)['checks']
        assert isinstance(checks,list) and 1<=len(checks)<=5 and all(isinstance(c,str) and 0<len(c)<=500 and '[[' not in c for c in checks)
        prompt='Judge whether the answer satisfies the problem specification.\n'+'\n'.join('- '+c for c in checks)+'\nGive your analysis, then end with exactly one final verdict: [[Correct]] or [[Incorrect]].'
        rows=await grade(prompt,dev)
        return dict(prompt=prompt,dev=rows,selected=e.accuracy(rows)>sum(items[k]['base'] for k in dev)/len(dev))
    arms=dict(zip(packets,await asyncio.gather(*(arm(n,ks) for n,ks in packets.items()))))
    e.dump(OUT/'freeze.json',arms)
    for label,ks in [('rewardbench',test),('judgebench',external)]:
        # Score each frozen rewrite too, so a tie retaining the original is distinguishable from no edit effect.
        prompts={'original':root,**{n:a['prompt'] for n,a in arms.items()}}
        rows=dict(zip(prompts,await asyncio.gather(*(grade(p,ks) for p in prompts.values()))))
        e.dump(OUT/(label+'.json'),rows)
    print('Complete',engine.saved.totals(),flush=True)

if __name__=='__main__':
    asyncio.run(main())
