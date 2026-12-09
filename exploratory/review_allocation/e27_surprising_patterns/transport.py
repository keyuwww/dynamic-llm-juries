"""Historical E21 check of the already specified order and length comparisons."""
import hashlib
import json
import numpy as np
from analyze import HERE,EX,MODELS,readgz,parse,ensemble_scores,components,bootstrap,digest


def main():
    folder=EX/'e21_review_allocation';pairs=readgz(folder/'pairs.json.gz')
    shape=(len(pairs),3,3,2);v=np.full(shape,np.nan);length=np.zeros(shape,int);stop=np.zeros(shape,bool)
    hashes={'pairs.json.gz':digest(folder/'pairs.json.gz')}
    for m,name in enumerate(MODELS):
        path=folder/(name+'.jsonl');raw={(r['h'],r['seed']):r for r in map(json.loads,path.open())}
        hashes[path.name]=digest(path)
        for i,p in enumerate(pairs):
            for s in range(3):
                for o,h in enumerate(p['hashes'][2:]):
                    r=raw[h,2101+s];x=parse(r['text'])
                    v[i,m,s,o]=np.nan if x is None else (x if o==0 else 1-x)
                    length[i,m,s,o]=r['n_out'];stop[i,m,s,o]=r['finish']=='stop'
    gold=np.array([p['gold'] for p in pairs]);d=ensemble_scores(v,length,gold)
    complete=np.isfinite(v).all((2,3))&stop.all((2,3));results=[];desc={}
    for b in sorted({p['bench'] for p in pairs}):
        ix=np.array([p['bench']==b for p in pairs]);metas=[];xx=[]
        for m,name in enumerate(MODELS):
            desc[b+'/'+name]=dict(n=int(ix.sum()),scores={k:float(x[ix,m].mean()) for k,x in d.items() if k!='jury'})
            for h,var,aa,bb in [('H1','primary','mixed3','same3'),('H2','primary','shortest','same3'),('H2','short_vs_long','shortest','longest')]:
                for variant in [var,var+'_complete_normal']:
                    mask=complete[:,m] if variant.endswith('complete_normal') else None
                    xx.append(components(d[aa][:,m],d[bb][:,m],mask,mask)[ix])
                    metas.append(dict(id=f'E21/{b}/{h}/{name}/{variant}',study='E21',bench=b,hypothesis=h,model=name,variant=variant,primary=False,kind='difference'))
        seed=int(hashlib.sha256(('E27-E21|'+b).encode()).hexdigest()[:8],16)
        x=np.stack(xx,1);results+=bootstrap(x,metas,seed)
        np.savez_compressed(HERE/('E21-'+b+'-sufficient.npz'),x=x,ids=np.array([p['id'] for p in pairs])[ix],metric_ids=np.array([m['id'] for m in metas]))
    earlier=set(np.load(HERE/'E26-arrays.npz')['ids'])|set(np.load(HERE/'E22-arrays.npz')['ids'])
    assert not earlier&{p['id'] for p in pairs}
    out=dict(status='Historical transport check added after inspecting E26 length reversal; fixed selectors, no new policy',
             n=len(pairs),calls_used=len(pairs)*18,cap=1024,seeds=[2101,2102,2103],results=results,descriptive=desc,source_sha256=hashes,analysis_sha256=digest(HERE/'transport.py'))
    (HERE/'historical-transport.json').write_text(json.dumps(out,indent=2,allow_nan=False))
    for r in results:
        if r['variant']=='short_vs_long':print(r['id'],round(100*r['effect'],2),[round(100*t,2) for t in r['ci95']])


if __name__=='__main__':main()
