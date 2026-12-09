"""Prepare source-verified correctness items and globally grouped outer folds."""
from collections import Counter,defaultdict
import hashlib
import json
from pathlib import Path
import random
import pandas as pd
from leakage_guard import components,assert_disjoint,normalize
import single_answer_search as s

OUT=s.HERE/'results/train_fit_rewardbench_v2'
SOURCES=s.HERE/'plans/train_fit_rewardbench_v2/sources'
BENCHES=('bff','rewardbench_reasoning')
ARMS=('guided_batch_4x3','guided_sequential_12','unguided_batch_4x3','unguided_sequential_12')


def source_items():
    old=json.loads((s.DEFAULT_OUT/'manifest.json').read_text())
    items=[dict(x,category='finance') for xs in old['parts'].values() for x in xs if x['bench']=='bff']
    provenance=json.loads((SOURCES/'provenance.json').read_text())
    assert hashlib.sha256((SOURCES/'rewardbench_filtered.parquet').read_bytes()).hexdigest()==provenance['sha256']
    rb=pd.read_parquet(SOURCES/'rewardbench_filtered.parquet')
    hep=pd.read_parquet(SOURCES/'humanevalpack_python.parquet')
    hepby={x.instruction:x for _,x in hep.iterrows()}
    prm=defaultdict(list)
    for line in (SOURCES/'prm800k_phase2_test.jsonl').open():
        x=json.loads(line);q=x['question'];prm[(q['problem'],'\n'.join(q['pre_generated_steps']).strip())].append(x)
    audit=[]
    for _,r in rb[rb.subset.isin(['math-prm','hep-python'])].iterrows():
        if r.subset=='math-prm':
            matches=prm[(r.prompt,r.rejected.strip())]
            assert matches and any(x['label']['finish_reason']=='found_error' for x in matches)
            assert any(r.chosen.strip()==x['question']['ground_truth_solution'].strip() for x in matches)
            category='math';source_id='MATH/'+s.digest(normalize(r.prompt))[:24]
            answers=[r.chosen,r.rejected]
        else:
            h=hepby[r.prompt]
            assert r.chosen==h.canonical_solution and r.rejected==h.buggy_solution
            category='code';source_id='HumanEval/'+str(h.task_id).split('/')[-1]
            # Restore common task signature for BOTH bodies, without solution leakage.
            answers=[h.declaration+r.chosen,h.declaration+r.rejected]
            for answer in answers:compile(answer,'<source code audit>','exec')
        qid='rb/'+source_id
        for label,answer in zip((1,0),answers):
            items.append(dict(bench='rewardbench_reasoning',category=category,qid=qid,
                key=f'rb/{int(r.id)}/{label}',turn=1,conv=[dict(role='user',content=r.prompt),dict(role='assistant',content=answer)],
                gold=label,ref=answers[0],source_row_id=int(r.id),source_subset=r.subset))
        audit.append(dict(row_id=int(r.id),category=category,source_id=source_id,verified=True,
                          verification='PRM ground truth + full generated steps + found_error' if category=='math' else 'Exact HumanEvalPack canonical/buggy source + common signature + compile'))
    assert len(audit)==611 and len(items)==2021
    return items,dict(passed=True,math_pairs=447,python_pairs=164,items=len(items),
        details=audit,limitations=['Source-verified labels; not new independent expert reannotation.',
        'Math correct/rejected answers have different author/style sources; shortcut learning remains possible.',
        'Code signature normalization is shared by positive and negative responses.'])


def make_folds(items):
    parent=list(range(len(items)))
    def root(i):
        while parent[i]!=i:parent[i]=parent[parent[i]];i=parent[i]
        return i
    def join(a,b):parent[root(a)]=root(b)
    for group in components(items):
        for i in group[1:]:join(group[0],i)
    prior={}
    for i,x in enumerate(items):
        if x.get('component'):
            if x['component'] in prior:join(prior[x['component']],i)
            else:prior[x['component']]=i
    links=s.near_links(items)
    for x in links:join(x['left'],x['right'])
    groups=defaultdict(list)
    for i in range(len(items)):groups[root(i)].append(i)
    groups=list(groups.values());random.Random(20261110).shuffle(groups);groups.sort(key=lambda g:-len(g))
    counts=[Counter() for _ in range(5)];sizes=[Counter() for _ in range(5)];assignment={}
    for group in groups:
        composition=Counter(items[i]['category'] for i in group)
        f=min(range(5),key=lambda j:(sum(counts[j][c] for c in composition),sum(sizes[j][c] for c in composition),j))
        component=s.digest(sorted(items[i]['key'] for i in group))[:20]
        for i in group:items[i]['component']=component;assignment[items[i]['key']]=f
        for c,n in composition.items():counts[f][c]+=1;sizes[f][c]+=n
    folds=[]
    for f in range(5):
        partition={p:[x['key'] for x in items if (assignment[x['key']]==f)==(p=='test')] for p in ('train','test')}
        folds.append(dict(id=f,parts=partition))
    return folds,links


def audit_folds(m):
    by={x['key']:x for x in m['items']};coverage=Counter();summary=[]
    assert len(by)==len(m['items'])
    for fold in m['folds']:
        parts={p:[by[k] for k in fold['parts'][p]] for p in ('train','test')}
        assert_disjoint(parts)
        assert {x['component'] for x in parts['train']}.isdisjoint(x['component'] for x in parts['test'])
        assert set(fold['parts']['train'])|set(fold['parts']['test'])==set(by)
        coverage.update(fold['parts']['test']);counts={}
        for p,xs in parts.items():
            counts[p]={}
            for c in ('finance','math','code'):
                ys=[x for x in xs if x['category']==c]
                assert {x['gold'] for x in ys}=={0,1}
                counts[p][c]=dict(responses=len(ys),groups=len({x['component'] for x in ys}),
                                  questions=len({(x['qid'],x['turn']) for x in ys}))
        summary.append(dict(fold=fold['id'],counts=counts))
    assert set(coverage)==set(by) and set(coverage.values())=={1}
    for link in m['near_duplicate_links']:
        assert m['items'][link['left']]['component']==m['items'][link['right']]['component']
    return dict(passed=True,folds=5,items=len(by),exactly_once_test_coverage=True,summary=summary)


def prepare(out=OUT,budget=500):
    if (out/'manifest.json').exists():
        m=json.loads((out/'manifest.json').read_text());assert m['integrity']==s.digest({k:v for k,v in m.items() if k!='integrity'});audit_folds(m);return m
    items,label_audit=source_items();folds,links=make_folds(items)
    m=dict(protocol='train-fit-rewardbench-v2',items=items,folds=folds,near_duplicate_links=links,
           original=json.loads((s.DEFAULT_OUT/'manifest.json').read_text())['original'],
           arms=ARMS,attempts=12,benchmarks=BENCHES,budget=budget,
           rates=s.RATES,models=s.MODEL_IDS,split_seed=20261110,
           settings=dict(judge_temperature=0,judge_seed=0,optimizer_temperature=.7,max_tokens=8192),
           sources={p.name:hashlib.sha256(p.read_bytes()).hexdigest() for p in SOURCES.iterdir() if p.is_file()},
           note='User authorized Stage A 40 searches. Train-only selection; no validation. Source-verified RB math/code. Stage B transfer is outside this run.')
    m['integrity']=s.digest(m);check=audit_folds(m)
    s.dump(out/'manifest.json',m);s.dump(out/'label_audit.json',label_audit);s.dump(out/'split_audit.json',check)
    return m


if __name__=='__main__':
    m=prepare();print(json.dumps(audit_folds(m),indent=2))
