"""Offline grouped outer folds for the next train-selected feasibility pilot.

Only prepares data and isolation checks. Does not run search or model inference.
"""
from collections import Counter, defaultdict
import json
from pathlib import Path
import random

from leakage_guard import components, assert_disjoint
import single_answer_search as s

OUT=s.HERE/'plans/train_fit_fivefold_v1'


def assert_training_keys(manifest,fold,bench,keys):
    """Call on each feedback packet before any future optimizer dispatch."""
    if bench not in s.BENCHES or not 0<=fold<5:
        raise ValueError('Unknown benchmark or fold')
    split=manifest['folds'][fold]['benchmarks'][bench]
    allowed=set(split['train']);forbidden=set(split['test'])
    if not set(keys).issubset(allowed) or set(keys)&forbidden:
        raise ValueError('Feedback includes a foreign or held-out item')


def audit(manifest):
    corpus={x['key']:x for x in manifest['corpus']}
    assert len(corpus)==len(manifest['corpus'])
    coverage=Counter();component_test_fold={};counts=[]
    for f in manifest['folds']:
        combined={'train':[],'test':[]};summary={}
        for b in s.BENCHES:
            split=f['benchmarks'][b]
            assert set(split['train'])|set(split['test'])=={k for k,x in corpus.items() if x['bench']==b}
            summary[b]={}
            for phase in ('train','test'):
                keys=split[phase];assert len(keys)==len(set(keys))
                xs=[corpus[k] for k in keys]
                assert all(x['bench']==b for x in xs)
                assert {x['gold'] for x in xs}=={0,1}
                combined[phase]+=xs
                summary[b][phase]=dict(responses=len(xs),conversations=len({x['qid'] for x in xs}),
                    questions=len({(x['qid'],x['turn']) for x in xs}),positive=sum(x['gold'] for x in xs))
                if phase=='test':
                    coverage.update(keys)
                    for x in xs:
                        group=x['fold_component']
                        assert component_test_fold.setdefault(group,f['fold'])==f['fold']
            assert_training_keys(manifest,f['fold'],b,split['train'])
        # This check combines BOTH benchmarks, including all histories/references.
        assert_disjoint(combined)
        assert {x['fold_component'] for x in combined['train']}.isdisjoint(x['fold_component'] for x in combined['test'])
        counts.append(dict(fold=f['fold'],benchmarks=summary))
    assert set(coverage)==set(corpus) and set(coverage.values())=={1}
    return dict(passed=True,folds=5,items=len(corpus),test_coverage_once=True,
                combined_benchmark_overlap_checks=True,counts=counts)


def prepare(out=OUT):
    source=s.DEFAULT_OUT/'manifest.json';old=json.loads(source.read_text());s.check_manifest(old)
    items=sorted([dict(x) for xs in old['parts'].values() for x in xs],key=lambda x:x['key'])
    assert len({x['key'] for x in items})==len(items)
    # Preserve earlier audited duplicate components and independently recheck exact
    # fingerprints. Additional near-text links are connected before fold assignment.
    parent=list(range(len(items)))
    def root(i):
        while parent[i]!=i:
            parent[i]=parent[parent[i]];i=parent[i]
        return i
    def join(a,b):parent[root(a)]=root(b)
    for group in components(items):
        for i in group[1:]:join(group[0],i)
    previous={}
    for i,x in enumerate(items):
        if x['component'] in previous:join(previous[x['component']],i)
        else:previous[x['component']]=i
    near=s.near_links(items)
    for link in near:join(link['left'],link['right'])
    groups=defaultdict(list)
    for i in range(len(items)):groups[root(i)].append(i)
    groups=list(groups.values());rng=random.Random(20261110);rng.shuffle(groups)
    groups.sort(key=lambda g:-len(g))
    bins=[[] for _ in range(5)];group_counts=[Counter() for _ in bins];row_counts=[Counter() for _ in bins]
    for group in groups:
        composition=Counter(items[i]['bench'] for i in group)
        fold=min(range(5),key=lambda f:(sum(group_counts[f][b] for b in composition),sum(row_counts[f][b] for b in composition),f))
        component=s.digest(sorted(items[i]['key'] for i in group))[:20]
        for i in group:items[i]['fold_component']=component
        bins[fold]+=group
        for b,n in composition.items():group_counts[fold][b]+=1;row_counts[fold][b]+=n
    assignment={items[i]['key']:f for f,indices in enumerate(bins) for i in indices}
    folds=[]
    for f in range(5):
        benches={b:{phase:[x['key'] for x in items if x['bench']==b and (assignment[x['key']]==f)==(phase=='test')]
                    for phase in ('train','test')} for b in s.BENCHES}
        folds.append(dict(fold=f,namespace=f'trainfit-v1/fold-{f}',benchmarks=benches))
    manifest=dict(protocol='train-fit-fivefold-data-v1',status='Prepared offline; no new search or model calls',
        source_manifest=str(source.relative_to(s.ROOT)),source_integrity=old['integrity'],split_seed=20261110,
        corpus=items,folds=folds,original_prompts=old['original'],original_prompt_hash=s.digest(old['original']),
        near_duplicate_links=near,
        isolation=dict(parent_selection='TRAIN ONLY; validation is not used in this proposed diagnostic',
          optimizer_feedback='Only keys in the current benchmark/fold training membership',
          starting_prompt='Original paper prompt only; never a prior fold winner or old evolved prompt',
          state='Independent namespace for benchmark/fold/method/seed; no shared learned state',
          optimizer_calls='Stateless requests; no conversation memory carried between folds',
          test='Freeze every fold winner before scoring any outer test fold; no test-driven revision',
          caches='No cross-fold reuse of evolved prompts, traces, feedback packets, profiles or selection histories',
          cv='Items rotate train/test roles across different folds by design; within each fold they are disjoint'),
        limitations=['Existing datasets and prior aggregate results have already been inspected: exploratory only.',
                    'Exact normalization and surface near-duplicate screening cannot prove semantic independence.',
                    'Twenty MT-Bench source conversations limit uncertainty; folds do not create new independent data.'])
    verification=audit(manifest);manifest['integrity']=s.digest(manifest)
    out.mkdir(parents=True,exist_ok=True)
    path=out/'manifest.json'
    if path.exists() and json.loads(path.read_text())['integrity']!=manifest['integrity']:
        raise RuntimeError('Refuse to overwrite different frozen folds; use a new version')
    s.dump(path,manifest);s.dump(out/'leakage_audit.json',verification)
    return manifest,verification


if __name__=='__main__':
    _,result=prepare();print(json.dumps(result,indent=2))
