"""Two-example curricula and retention on independent USR dialogue contexts."""
import asyncio
import fcntl
import hashlib
import json
import random
import re
import sys
import time
from itertools import combinations
from pathlib import Path
from statistics import mean

import numpy as np

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / 'e10_rubric_search'))
from run import Engine, load, save, norm, corr
from memory import REV, SentenceTransformer, torch

OUT = HERE / 'results'
DEADLINE = 1794832800  # 12:40 UTC, November 16
METHODS = ('behavior', 'semantic', 'random')
PROBES = [
    'Check whether the reply addresses the most recent conversational move before rewarding shared subject matter.',
    'Consider whether the reply gives the other speaker a natural, specific way to continue the conversation.',
    'Check whether facts and personal details in the reply are consistent with the dialogue and available background.',
    'Penalize generic, repeated or awkward wording when it makes the reply less useful in this exchange.',
    'Distinguish a plausible standalone sentence from a response that actually develops this particular exchange.',
]

def prepare():
    data, plans, hashes = {}, {}, {}
    contexts, openings, replies = set(), set(), set()
    for task in ('tc', 'pc'):
        path = HERE / (task + '.json')
        hashes[task] = hashlib.sha256(path.read_bytes()).hexdigest()
        docs = data[task] = {}
        for i, item in enumerate(load(path)):
            doc = f'{task}-{i:02}'
            context = item['context'].strip()
            opening = norm(context.splitlines()[0])
            if norm(context) in contexts or (len(opening) >= 24 and opening in openings):
                continue
            candidates = item['responses'][:]
            random.Random('e12' + doc).shuffle(candidates)
            chosen, seen = [], set()
            for r in candidates:
                key = norm(r['response'])
                if not key or key in replies or key in seen:
                    continue
                assert len(r['Overall']) == 3 and all(1 <= v <= 5 for v in r['Overall'])
                chosen.append(dict(text=r['response'].strip(), gold=mean(r['Overall'])))
                seen.add(key)
                if len(chosen) == 4:
                    break
            if len(chosen) == 4:
                docs[doc] = dict(context=context, background=item['fact'].strip(), replies=chosen)
                contexts.add(norm(context)); openings.add(opening); replies.update(seen)
        ids = sorted(docs)
        random.Random(1280).shuffle(ids)
        for fold in range(3):
            test = ids[fold::3]
            pool = sorted(set(ids) - set(test))
            random.Random(1280 + fold).shuffle(pool)
            plans[f'{task}-{fold}'] = dict(train=pool[8:], dev=pool[:8], test=test)
            assert len(set(pool + test)) == len(pool + test) == len(docs)
    return dict(data=data, plans=plans, source_sha256=hashes)

def prompt(doc, reply, rubric):
    return ('Rate the overall quality of the proposed next reply in this dialogue on a scale from 1 (very poor) to 5 (excellent). '
            'Consider the conversation and any relevant background.\nAdditional judging guidance:\n' + rubric +
            '\nBackground:\n' + doc['background'] + '\nDialogue:\n' + doc['context'] +
            '\nProposed next reply:\n' + reply + '\nReturn one integer from 1 to 5.')

def parse(raw):
    m = re.fullmatch(r'(?:score\s*:\s*)?([1-5])(?:\.0)?[.!]?', raw.strip(), re.I)
    return int(m[1]) if m else None

def incident(doc, pred):
    choices = [(hi['gold'] - lo['gold'], pred[j] - pred[i], i, j)
               for i, hi in enumerate(doc['replies']) for j, lo in enumerate(doc['replies'])
               if hi['gold'] > lo['gold'] and pred[i] <= pred[j]]
    return max(choices) if choices else None

def similarity(a,b):
    union = a | b
    return len(a & b) / len(union) if union else 0.

async def main(seed_offset=0):
    assert seed_offset in (0,100,200)
    dest_root=OUT if seed_offset==0 else OUT/f'seed-{seed_offset}'
    dest_root.mkdir(exist_ok=True)
    manifest = prepare()
    if (OUT / 'manifest.json').exists(): assert load(OUT / 'manifest.json') == manifest
    save(OUT / 'manifest.json', manifest)
    assert parse('Score: 4') == 4 and parse('5 or 1') is None and parse('0') is None
    assert similarity({1,2}, {2,3}) == 1/3 and similarity(set(),set()) == 0
    if '--check' in sys.argv:
        print({k:len(v) for k,v in manifest['data'].items()}); return
    engine = Engine(OUT, budget=5.94)
    await engine.init()
    torch.set_num_threads(2)
    encoder = SentenceTransformer(str(Path.home()/'.cache/huggingface/hub/models--sentence-transformers--all-MiniLM-L6-v2/snapshots'/REV),device='cpu',local_files_only=True)
    async def ask(text, phase, seed=None, cap=32):
        if time.time() >= DEADLINE - 60: raise RuntimeError('Time limit')
        rec = await engine.call('9b',[dict(role='user',content=text)],dict(phase=phase),seed=seed,max_tokens=cap)
        return rec['response']['outputs'][0]['text'].strip()
    async def grade(docs, ids, rubric, phase):
        cases = [(d,r['text']) for d in ids for r in docs[d]['replies']]
        raw = await asyncio.gather(*(ask(prompt(docs[d],text,rubric),phase) for d,text in cases))
        s = [parse(x) for x in raw]; bad = [i for i,v in enumerate(s) if v is None]
        if len(bad) > .05*len(s): raise RuntimeError(f'Invalid score panel {phase}: {len(bad)}/{len(s)}')
        return dict(scores={d:[3 if x is None else x for x in s[i*4:i*4+4]] for i,d in enumerate(ids)}, invalid=bad)
    def evidence(d, x):
        i,j=x['i'],x['j']; a,b=d['replies'][i],d['replies'][j]
        return (f"Background: {d['background']}\nDialogue: {d['context']}\nPreferred reply: {a['text']} "
                f"(human {a['gold']:.2f}, judge {x['base'][i]}).\nLower-rated reply: {b['text']} "
                f"(human {b['gold']:.2f}, judge {x['base'][j]}).")
    for slug, split in manifest['plans'].items():
        dest = dest_root / slug; dest.mkdir(exist_ok=True)
        if (dest/'freeze.json').exists(): continue
        task,fold=slug.split('-'); docs=manifest['data'][task]; train=split['train']
        panels=[]
        for rubric in ['',*PROBES]:
            panels.append(await grade(docs,train,rubric,'train-probe'))
        incidents={}
        for d in train:
            if any(any(j//4==train.index(d) for j in panel['invalid']) for panel in panels):continue
            base=panels[0]['scores'][d]; event=incident(docs[d],base)
            if event is None:continue
            gap,_,i,j=event
            fixes=[p['scores'][d][i]>p['scores'][d][j] for p in panels[1:]]
            incidents[d]=dict(i=i,j=j,gap=gap,base=base,profile=fixes[:4],unseen_probe=fixes[4])
        ordered=sorted(incidents)
        assert len(ordered)>=6
        diag=await asyncio.gather(*(ask('Describe in up to 25 words one general quality difference that could explain the human preference. Avoid topic names.\n'+evidence(docs[d],incidents[d]),'diagnosis',cap=128) for d in ordered))
        assert all(diag)
        vectors=encoder.encode(diag,normalize_embeddings=True,show_progress_bar=False)
        for d,v in zip(ordered,diag):incidents[d]['diagnosis']=v
        masks={d:{j for j,on in enumerate(x['profile']) if on} for d,x in incidents.items()}
        anchors=sorted(ordered,key=lambda d:(not bool(masks[d]),-incidents[d]['gap'],d))[:2]
        arms={}
        for method in METHODS:
            path=['']; rounds=[]; used=set(anchors)
            for r,anchor in enumerate(anchors):
                pool=sorted(set(ordered)-used)
                random.Random(f'1280:{slug}:{r}').shuffle(pool)
                if method=='behavior': partner=max(pool,key=lambda d:similarity(masks[d],masks[anchor]))
                elif method=='semantic': partner=max(pool,key=lambda d:float(vectors[ordered.index(d)]@vectors[ordered.index(anchor)]))
                else: partner=pool[0]
                used.add(partner)
                pair='\n\n'.join(evidence(docs[d],incidents[d]) for d in (anchor,partner))
                msg=('Write one conditional rule for judging dialogue reply quality that is supported by BOTH examples. '
                     'Generalize beyond their topics. Keep it under 30 words. Return only the rule, or SKIP if no shared rule is justified.\n'
                     'Current learned rules:\n'+path[-1]+'\nTwo training disagreements:\n'+pair)
                note=await ask(msg,'lesson',1300+seed_offset+r,160)
                valid=bool(note.strip()) and len(note.split())<=40 and not note.upper().startswith('SKIP')
                path.append((path[-1]+'\n- '+note).strip() if valid else path[-1])
                rounds.append(dict(anchor=anchor,partner=partner,note=note,accepted=valid))
            dev=[await grade(docs,split['dev'],rub,'dev') for rub in path]
            scores=[mean(corr([v['gold'] for v in docs[d]['replies']],panel['scores'][d]) for d in split['dev']) for panel in dev]
            arms[method]=dict(path=path,rounds=rounds,dev=dev,dev_rho=scores,selected=int(np.argmax(scores)))
        save(dest/'freeze.json',dict(arms=arms,incidents=incidents,train_probes=panels,anchors=anchors))
        print('freeze',slug,len(incidents),round(engine.spent,3),flush=True)
    for slug,split in manifest['plans'].items():
        dest=dest_root/slug
        if (dest/'test.json').exists():continue
        docs=manifest['data'][slug.split('-')[0]];f=load(dest/'freeze.json')
        rubrics=sorted({rub for arm in f['arms'].values() for rub in arm['path']})
        test={rub:await grade(docs,split['test'],rub,'test') for rub in rubrics}
        save(dest/'test.json',test)
        print('test',slug,round(engine.spent,3),flush=True)
    assert not engine.saved.unresolved()
    save(dest_root/'completion.json',dict(cost=engine.spent,calls=engine.calls,finished=time.time()))
if __name__=='__main__':
    with (OUT/'lock').open('a') as lock:
        fcntl.flock(lock,fcntl.LOCK_EX|fcntl.LOCK_NB)
        asyncio.run(main())
