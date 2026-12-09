import csv
import gzip
import hashlib
import json
import re
import sys
from pathlib import Path
import numpy as np

HERE = Path(__file__).resolve().parent
PRIOR = HERE.parent / 'e23_e25_review_evidence'
sys.path.insert(0, str(PRIOR))
from pairs import content, present
sys.path.insert(0, str(HERE.parent / 'e21_review_allocation'))
from policy import parse, canonical, decision
from analyze import boot
SEEDS = [25101, 25102, 25103]


def load(name):
    return json.loads(gzip.decompress((PRIOR / name).read_bytes()))


def hash_text(text):
    return hashlib.sha256(text.encode()).hexdigest()


def save(name, data):
    path = HERE / name
    if path.exists():
        assert json.loads(path.read_text()) == data, name
    else:
        path.write_text(json.dumps(data, indent=2, ensure_ascii=False))


def prepare():
    eligible = load('human-stress-pairs.json.gz')
    pairs = {r['id']: r for r in load('human-pairs.json.gz')}
    sources = {r['id']: r for r in load('human-source-inputs.json.gz')}
    traces = {r['id']: r for r in load('human-traces.json.gz')}
    keys = load('human-oracle-pairs.json.gz')
    cached = {r['h']: parse(r['text']) for r in map(json.loads, (PRIOR/'human-llama-oracle.jsonl').open())}
    items, teacher_prompts = [], {}
    for task_id in sorted(eligible):
        pair, source = pairs[task_id], sources[task_id]
        probe = source['probes'][pair['active']]
        choice = decision(canonical([cached[h] for h in keys[task_id]]))
        advice = None
        if choice != .5:
            generator = pair['generators'][0 if choice else 1]
            advice = traces[task_id]['runs'][generator][pair['active']][1]
        teacher = ('Predict the expected output of the function described below for the supplied input arguments. '
            'You have no execution tools. Base your answer on the specification. '
            'Return only one line beginning PREDICTION: followed by a Python representation of the expected result. '
            'If you cannot determine the result, return PREDICTION: ABSTAIN.\n\n[SPECIFICATION]\n'
            + source['spec'].strip() + '\n\n[INPUT ARGUMENTS]\n' + json.dumps(probe, ensure_ascii=False))
        h = hash_text(teacher)
        teacher_prompts[h] = teacher
        items.append(dict(id=task_id, gold=pair['gold'], spec=source['spec'], input=probe,
            codes=[present(source['candidates'][g]) for g in pair['generators']],
            cached_advice=advice, teacher_hash=h))
    assert len(items)==91 and sum(r['cached_advice'] is not None for r in items)==47
    save('items.json', items)
    save('teacher-prompts.json', teacher_prompts)


def build():
    items = json.loads((HERE/'items.json').read_text())
    raw = [json.loads(line) for line in (HERE/'llama.jsonl').read_text().splitlines()]
    assert len(raw)==91 and len({r['h'] for r in raw})==91
    teacher = {r['h']: r['text'] for r in raw}
    inventory, prompts = [], {}
    for item in items:
        text = teacher[item['teacher_hash']]
        matches = re.findall(r'^\s*PREDICTION:\s*(.+)$', text, re.MULTILINE)
        prediction = matches[-1].strip() if matches else None
        if prediction and prediction.strip(' .').upper()=='ABSTAIN':
            prediction = None
        record = dict(id=item['id'],gold=item['gold'],fresh_advice=prediction,hashes={})
        for arm, advice in [('baseline',None),('cached',item['cached_advice']),('fresh',prediction)]:
            record['hashes'][arm]=[]
            for reverse in [False,True]:
                codes = item['codes'][::-1] if reverse else item['codes']
                message = content(item['spec'], codes)
                prefix,ending = message.rsplit('\n\nReason briefly.',1)
                extra = '\n\n[INPUT ARGUMENTS]\n'+json.dumps(item['input'],ensure_ascii=False)
                extra += '\n\n[UNVERIFIED EXPECTED-OUTPUT PREDICTION]\n'
                extra += advice if advice is not None else 'No prediction supplied.'
                extra += '\nAny supplied prediction is another model\'s guess and may be wrong. Evaluate the programs yourself.'
                prompt = prefix+extra+'\n\nReason briefly.'+ending
                assert all(s not in prompt for s in ['[ONE OBSERVED TEST]', 'matches the reference on this input:'])
                h=hash_text(prompt);prompts[h]=prompt;record['hashes'][arm].append(h)
            if advice is None:assert record['hashes'][arm]==record['hashes']['baseline']
        inventory.append(record)
    save('pairs.json',inventory);save('qwen-prompts.json',prompts)
    print('Fresh predictions:',sum(r['fresh_advice'] is not None for r in inventory),'Qwen calls:',len(prompts)*len(SEEDS))


def score():
    pairs=json.loads((HERE/'pairs.json').read_text())
    records=[json.loads(s) for s in (HERE/'qwen.jsonl').read_text().splitlines()]
    raw={(r['h'],r['seed']):r for r in records}
    assert len(raw)==len(records)
    expected={(h,s) for r in pairs for hs in r['hashes'].values() for h in hs for s in SEEDS}
    assert set(raw)==expected
    rows=[]
    for pair in pairs:
        for seed in SEEDS:
            row=dict(id=pair['id'],seed=seed,gold=pair['gold'])
            for arm in ['baseline','cached','fresh']:
                rec=[raw[h,seed] for h in pair['hashes'][arm]]
                votes=[parse(r['text']) for r in rec]
                strict=[parse(r['text'],strict=True) for r in rec]
                for suffix,v in [('',votes),('_strict',strict)]:
                    win=decision(canonical(v));row[arm+suffix]=win if pair['gold'] else 1-win
                row[arm+'_readable']=all(v is not None for v in votes)
                row[arm+'_tokens']=sum(r['n_in']+r['n_out'] for r in rec)
            for suffix,strict in [('',False),('_strict',True)]:
                repeat=[]
                for other in SEEDS:
                    if other==seed:continue
                    vs=[parse(raw[h,s]['text'],strict=strict) for s in [seed,other] for h in pair['hashes']['baseline']]
                    win=decision(canonical(vs[:2])+canonical(vs[2:]));repeat.append(win if pair['gold'] else 1-win)
                row['repeated'+suffix]=float(np.mean(repeat))
            rows.append(row)
    with (HERE/'decisions.csv').open('w') as stream:
        writer=csv.DictWriter(stream,fieldnames=list(rows[0]));writer.writeheader();writer.writerows(rows)
    groups={r['id']:[x for x in rows if x['id']==r['id']] for r in pairs}
    out={}
    for label,keys,suffix in [('all',list(groups),''),('strict',list(groups),'_strict'),
        ('complete',[k for k,v in groups.items() if all(all(r[a+'_readable'] for a in ['baseline','cached','fresh']) for r in v)],'')]:
        def values(arm):
            key=arm+suffix
            return np.array([np.mean([r[key] for r in groups[k]]) for k in keys])
        vals={a:values(a) for a in ['baseline','cached','fresh','repeated']}
        out[label]=dict(n=len(keys),accuracy={a:float(v.mean()) for a,v in vals.items()},
            contrasts={a+'-'+b:boot(vals[a]-vals[b]) for a,b in [('cached','baseline'),('fresh','baseline'),('fresh','cached'),('cached','repeated'),('fresh','repeated')]})
    out['seeds']={str(s):{a:float(np.mean([r[a] for r in rows if r['seed']==s])) for a in ['baseline','cached','fresh','repeated']} for s in SEEDS}
    out['changes']={}
    for arm in ['cached','fresh']:
        delta=np.array([r[arm]-r['baseline'] for r in rows])
        out['changes'][arm]=dict(improved=int((delta>0).sum()),worsened=int((delta<0).sum()),
            recovered_credit=float(np.maximum(delta,0).sum()),lost_credit=float(np.maximum(-delta,0).sum()),
            missing_vote_rounds=sum(not r[arm+'_readable'] for r in rows))
    out['calls']=dict(qwen=len(records),llama=91)
    out['mean_qwen_tokens_per_round']={a:float(np.mean([r[a+'_tokens'] for r in rows])) for a in ['baseline','cached','fresh']}
    (HERE/'results.json').write_text(json.dumps(out,indent=2))
    print(json.dumps(out['all'],indent=2))


if __name__=='__main__':
    {'prepare':prepare,'build':build,'score':score}[sys.argv[1]]()
