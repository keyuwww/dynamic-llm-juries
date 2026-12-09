"""Independent raw-record, deduplication and regression checks for the E28 screen."""
import hashlib,itertools,json,re,sys
from pathlib import Path
import numpy as np
from features import extract_prompt,readgz,digest,output_features,parse
from analyze import load,prepare,SPEC,controls,rank
HERE=Path(__file__).resolve().parent;EX=HERE.parent
NAMES={'E26':'e26_disagreement_generalization','E21':'e21_review_allocation','E22':'e22_review_confirmation'}

def scalar_credit(v,g):
    v=[x for x in v if x is not None];s=sum(2*x-1 for x in v)
    pred=1 if s>0 else 0 if s<0 else .5
    return pred if g else 1-pred

def main():
    all_hashes={};norm_hashes={};errors=[];checked=0
    for study,dirname in NAMES.items():
        f,meta=load(study);root=EX/dirname;pairs=readgz(root/'pairs.json.gz');prompts=readgz(root/'prompts.json.gz');offset=2 if study=='E21' else 0
        qs=[extract_prompt(prompts[p['hashes'][offset]])[0] for p in pairs]
        all_hashes[study]={hashlib.sha256(q.encode()).hexdigest() for q in qs}
        norm_hashes[study]={hashlib.sha256(re.sub(r'\s+',' ',q.strip().casefold()).encode()).hexdigest() for q in qs}
        assert len(all_hashes[study])==len(qs)
        for model in meta['models']:
            raw={(r['h'],r['seed']):r for r in map(json.loads,(root/(model+'.jsonl')).open())}
            for i in np.linspace(0,len(pairs)-1,17,dtype=int):
                p=pairs[i];hs=p['hashes'][offset:offset+2];q,a,b=extract_prompt(prompts[hs[0]])
                vs=[]
                for seed in meta['seeds']:
                    vv=[]
                    for o,h in enumerate(hs):
                        v=parse(raw[h,seed]['text']);vv.append(None if v is None else v if o==0 else 1-v)
                    vs.append(vv)
                gain=np.mean([scalar_credit(vs[a]+vs[b],p['gold']) for a,b in itertools.combinations(range(3),2)])-np.mean([scalar_credit(v,p['gold']) for v in vs])
                assert np.isclose(gain,f[model]['gain'][i])
                for signal in range(3):
                    others=[k for k in range(3) if k!=signal]
                    credit=scalar_credit(vs[others[0]]+vs[others[1]],p['gold'])
                    assert credit==f[model][f'future_accuracy_s{signal}'][i]
                checked+=1
            for spec in SPEC:
                if spec[0] in ['H09','H10']:continue
                row,d=prepare(f[model],meta,spec)
                if d is None:continue
                # Independent projection-matrix check, distinct from lstsq/moment implementation.
                residualizer=np.eye(d['C'].shape[0])-d['C']@np.linalg.pinv(d['C'])
                xx=residualizer@d['X'];yy=residualizer@d['Y']
                other=np.corrcoef(xx,yy)[0,1];errors.append(abs(row['r']-other))
    exact={a+'/'+b:len(all_hashes[a]&all_hashes[b]) for a,b in itertools.combinations(NAMES,2)}
    norm={a+'/'+b:len(norm_hashes[a]&norm_hashes[b]) for a,b in itertools.combinations(NAMES,2)}
    assert not any(exact.values()) and not any(norm.values())
    assert max(errors)<1e-10
    r=json.loads((HERE/'results.json').read_text());primary=r['studies'][0]['primary']
    assert len(primary)==56 and len({x['hypothesis'] for x in primary})==20
    assert all(-1<=x['r']<=1 for study in r['studies'] for x in study['primary'] if x['r'] is not None)
    result=dict(raw_question_model_checks=checked,partial_correlation_checks=len(errors),max_projection_error=max(errors),exact_question_overlap=exact,normalized_question_overlap=norm,
                primary_tests=len(primary),supported_tests=sum(x.get('holm',1)<.05 for x in primary),
                missing_primary_tests=sum(x['status']!='ok' for x in primary),
                sha256={p.name:digest(p) for p in HERE.glob('*.py')})
    (HERE/'verification.json').write_text(json.dumps(result,indent=2));print(json.dumps(result,indent=2))

if __name__=='__main__':main()
