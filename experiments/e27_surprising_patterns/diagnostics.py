"""Post-outcome examples, rationale-mode description, and independent arithmetic checks."""
import gzip
import hashlib
import itertools
import json
import re
import numpy as np
from analyze import HERE, EX, MODELS, readgz, ensemble_scores, digest, components, bootstrap


def scalar_credit(votes,gold):
    good=[x for x in votes if np.isfinite(x)]
    if not good or sum(good)*2==len(good):return .5
    return float((sum(good)*2>len(good))==bool(gold))


def main():
    a=np.load(HERE/'E26-arrays.npz');v=a['votes'];gold=a['gold']
    pairs=readgz(EX/'e26_disagreement_generalization/pairs.json.gz')
    r=json.loads((HERE/'results.json').read_text())
    old=json.loads((EX/'e26_disagreement_generalization/output-audit.json').read_text())
    for name in MODELS:
        assert r['source_sha256']['E26'][name+'.jsonl']==old['models'][name]['sha256']
    ix=np.random.default_rng(27001).choice(len(v),40,replace=False)
    d=ensemble_scores(v[ix],a['lengths'][ix],gold[ix])
    for ii,i in enumerate(ix):
        for m in range(3):
            same=np.mean([scalar_credit(v[i,m,:,o],gold[i]) for o in range(2)])
            mixed=np.mean([scalar_credit([v[i,m,s,o] for s in ss]+[v[i,m,t,1-o]],gold[i])
                           for o in range(2) for ss in itertools.combinations(range(3),2) for t in range(3)])
            assert abs(same-d['same3'][ii,m])<1e-12
            assert abs(mixed-d['mixed3'][ii,m])<1e-12
            shortest=[]
            for o in range(2):
                ll=a['lengths'][i,m,:,o];seeds=np.flatnonzero(ll==ll.min())
                shortest.append(np.mean([scalar_credit([v[i,m,s,o]],gold[i]) for s in seeds]))
            assert abs(np.mean(shortest)-d['shortest'][ii,m])<1e-12
        jur=[]
        for seeds in itertools.product(range(3),repeat=3):
            for orders in itertools.product(range(2),repeat=3):
                if len(set(orders))==2:
                    jur.append(scalar_credit([v[i,m,seeds[m],orders[m]] for m in range(3)],gold[i]))
        assert abs(np.mean(jur)-d['jury'][ii])<1e-12
    desc={};raws={};all_direct=np.zeros_like(v,dtype=bool)
    for m,name in enumerate(MODELS):
        path=EX/'e26_disagreement_generalization'/(name+'.jsonl')
        raw={(z['h'],z['seed']):z for z in map(json.loads,path.open())};raws[name]=raw
        direct=np.zeros((len(pairs),3,2),bool)
        for i,p in enumerate(pairs):
            for s in range(3):
                for o,h in enumerate(p['hashes']):
                    t=raw[h,2601+s]['text'].strip().replace('**','')
                    direct[i,s,o]=bool(re.fullmatch(r'VERDICT:\s*[AB]',t,re.I))
        all_direct[:,m]=direct
        for b in ['helpsteer','rb2','judgebench']:
            select=np.array([p['bench']==b for p in pairs]);valid=np.isfinite(v[:,m])
            correct=v[:,m]==gold[:,None,None];dd=direct&valid;rr=(~direct)&valid
            md=[];mr=[];item_ids=[]
            for i in np.flatnonzero(select):
                for o in range(2):
                    if dd[i,:,o].any() and rr[i,:,o].any():
                        md.append(float(correct[i,:,o][dd[i,:,o]].mean()))
                        mr.append(float(correct[i,:,o][rr[i,:,o]].mean()))
                        item_ids.append(pairs[i]['id'])
            desc[name+'/'+b]=dict(direct_fraction=float(dd[select].sum()/valid[select].sum()),
                direct_accuracy=float(correct[select][dd[select]].mean()) if dd[select].sum() else None,
                rationale_accuracy=float(correct[select][rr[select]].mean()),mixed_question_orders=len(md),
                unique_mixed_questions=len(set(item_ids)),matched_direct_accuracy=float(np.mean(md)) if md else None,
                matched_rationale_accuracy=float(np.mean(mr)) if mr else None)
    (HERE/'rationale-mode-descriptive.json').write_text(json.dumps(dict(status='Descriptive post-outcome analysis; no causal or significance claim',cells=desc),indent=2))
    # Test whether the length reversal survives normal completion and explicit explanations.
    scores=ensemble_scores(v,a['lengths'],gold);length_checks=[]
    complete=np.isfinite(v).all((2,3))&a['stopped'].all((2,3))
    explained=complete&(~all_direct).all((2,3))
    for b in sorted({p['bench'] for p in pairs}):
        select=np.array([p['bench']==b for p in pairs]);metas=[];xx=[]
        for m,name in enumerate(MODELS):
            for variant,mask in [('short_long_complete',complete[:,m]),('short_long_all_explained',explained[:,m])]:
                xx.append(components(scores['shortest'][:,m],scores['longest'][:,m],mask,mask)[select])
                metas.append(dict(id=f'E26/{b}/H2/{name}/{variant}',study='E26',bench=b,hypothesis='H2',model=name,variant=variant,primary=False,kind='difference'))
        seed=int(hashlib.sha256(('E27-length-check|'+b).encode()).hexdigest()[:8],16)
        x=np.stack(xx,1);length_checks+=bootstrap(x,metas,seed)
        np.savez_compressed(HERE/('length-check-'+b+'-sufficient.npz'),x=x,ids=a['ids'][select],metric_ids=np.array([m['id'] for m in metas]))
    (HERE/'length-sensitivity.json').write_text(json.dumps(dict(status='Post-outcome robustness tests; subset changes are not causal interventions',results=length_checks),indent=2))
    candidates=[]
    for i,p in enumerate(pairs):
        if p['bench']!='rb2':continue
        for o in range(2):
            vv=v[i,2,:,o];le=a['lengths'][i,2,:,o]
            if not np.isfinite(vv).all() or not a['stopped'][i,2,:,o].all():continue
            low,high=int(np.argmin(le)),int(np.argmax(le))
            if le[low]==le[high] or vv[low]==vv[high]:continue
            candidates.append((hashlib.sha256(('E27-case|'+p['id']+'|'+str(o)).encode()).hexdigest(),i,o,low,high,int(vv[high]==p['gold'])))
    selected=[]
    for high_right in [1,0]:
        used=set()
        for _,i,o,lo,hi,correct in sorted(candidates):
            if correct!=high_right or pairs[i]['id'] in used:continue
            used.add(pairs[i]['id']);p=pairs[i];raw=raws['nano']
            selected.append(dict(id=p['id'],bench=p['bench'],category=p['category'],question=p['question'],winner=p['winner'],loser=p['loser'],gold=p['gold'],order=o,longer_correct=bool(correct),short=raw[p['hashes'][o],2601+lo],long=raw[p['hashes'][o],2601+hi]))
            if len(used)==2:break
    (HERE/'examples.json').write_text(json.dumps(selected,indent=2))
    audit=dict(independent_scalar_replay_questions=40,models=3,methods=['same-order majority','balanced three-vote majority','shortest selection','diverse jury'],
               source_hashes_match_original_audit=True,baseline_reproduction='verified in analyze.py',
               examples_rule='Two hashed distinct questions in each direction: longer correct and longer wrong; no hand-picked best case',
               no_new_inference=True,analysis_sha256=digest(HERE/'analyze.py'),followup_sha256=digest(HERE/'counter_position.py'))
    (HERE/'verification.json').write_text(json.dumps(audit,indent=2))
    print('Independent scalar replay and original source hashes passed; saved reproducible cases and mode descriptions.')


if __name__=='__main__':main()
