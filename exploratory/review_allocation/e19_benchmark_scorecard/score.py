"""Run locally with pandas, numpy and pyarrow. No network or model calls."""
from pathlib import Path
import json
import numpy as np
import pandas as pd

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
DATA = ROOT / 'experiments/cross_benchmark/data'
PREV = ROOT / 'experiments/e12_repair_groups/results'
TRAIN = ROOT / 'experiments/judge_evolution_published/results/train_fit_rewardbench_v2'
MODELS = ['qwen3.5-9b', 'gpt-oss-120b']
def read(path):
    return json.loads(path.read_text())

def cached(name, models=MODELS):
    x = pd.read_pickle(DATA / f'{name}_decisions.pkl')
    return x[x.condition.eq('none') & x.judge.isin(models)].copy()

def interval(data, difference):
    groups = data.assign(delta=difference).groupby('group').delta.agg(['sum','count'])
    rng = np.random.default_rng(1901)
    idx = rng.integers(len(groups), size=(4000,len(groups)))
    draws = groups['sum'].to_numpy()[idx].sum(axis=1) / groups['count'].to_numpy()[idx].sum(axis=1)
    return np.quantile(draws,[.025,.975]).tolist()

def broad():
    rows=[]
    for file in sorted(DATA.glob('*_decisions.pkl')):
        name=file.stem.removesuffix('_decisions')
        x=cached(name)
        for model,y in x.groupby('judge'):
            assert not y.key.duplicated().any()
            y=y.assign(hit=y.parsed.eq(1)&y.verdict.eq(y.gold))
            pair=y.fmt.iloc[0]=='pair'
            if pair:
                assert y.groupby('pair_id').size().eq(2).all()
                assert y.groupby('pair_id').gold.sum().eq(1).all()
            for cat,z in [('All',y),*y.groupby('category')]:
                rows.append(dict(benchmark=name,judge=model,category=cat,
                    units=z.pair_id.nunique() if pair else len(z),calls=len(z),groups=z.group.nunique(),
                    invalid=int(z.parsed.ne(1).sum()),accuracy=z.hit.mean(),
                    balanced=z.groupby('gold').hit.mean().mean() if z.gold.nunique()==2 else None,
                    both=z.groupby('pair_id').hit.all().mean() if pair else None))
    return pd.DataFrame(rows)

def finance(model='qwen3.5-9b'):
    pairs=pd.read_pickle(DATA/'bffpair_items.pkl').query('order==0').copy()
    scores=cached('bff', [model]).set_index(['question_key','response'])
    assert scores.index.is_unique
    for side in ['a','b']:
        index=pd.MultiIndex.from_arrays([pairs.question_key,pairs['resp_'+side]])
        assert index.isin(scores.index).all()
        y=scores.reindex(index)
        assert (y.gold.to_numpy()==(pairs.gold if side=='a' else 1-pairs.gold)).all()
        pairs[side]=np.where(y.parsed.eq(1),y.verdict,np.nan)
    direct=cached('bffpair', [model])
    assert not direct.duplicated(['pair_id','order']).any()
    assert direct.groupby('pair_id').order.nunique().eq(2).all()
    direct['hit']=direct.parsed.eq(1)&direct.verdict.eq(direct.gold)
    pairs['direct']=pairs.pair_id.map(direct.groupby('pair_id').hit.mean())
    assert pairs.direct.notna().all()
    pairs['review']=pairs.a.eq(pairs.b)|pairs[['a','b']].isna().any(axis=1)
    strict=pairs.a.gt(pairs.b).eq(pairs.gold)
    pairs['scalar']=np.where(pairs.review,.5,strict)
    pairs['hybrid']=np.where(pairs.review,pairs.direct,strict)
    return pairs[['pair_id','group','category','review','scalar','direct','hybrid']]

def reward():
    files=sorted((TRAIN/'evaluations').glob('rewardbench*__baseline/original_test_qwen3.5-9b.json'))
    assert files
    base=pd.DataFrame([r for f in files for r in read(f)])
    arms=pd.read_csv(TRAIN/'heldout_predictions.csv').query("bench=='rewardbench_reasoning'")
    ext=pd.DataFrame(read(HERE/'starling.json')['rows']).set_index('id')
    src=pd.read_parquet(ROOT/'experiments/judge_evolution_published/plans/train_fit_rewardbench_v2/sources/rewardbench_filtered.parquet').set_index('id')
    src=src[src.subset.isin(ext.subset)]
    assert src.index.is_unique and ext.index.is_unique
    frames=[]
    for arm,y in [('original',base),*arms.groupby('arm')]:
        y=y.copy()
        y['id']=y.item.str.split('/').str[1].astype(int)
        assert not y.duplicated(['id','gold']).any()
        assert y.groupby('id').size().eq(2).all()
        pred=y.assign(value=y.pred.where(y.valid)).pivot(index='id',columns='gold',values='value')
        z=ext.loc[pred.index].copy()
        assert set(z.index)==set(ext.index) and z.subset.equals(src.loc[z.index,'subset'])
        z['group']=y.groupby('id').component.first()
        z['review']=pred.isna().any(axis=1)|pred[0].eq(pred[1])
        z['scalar']=np.where(z.review,.5,pred[1]>pred[0])
        z['published']=(z.chosen.gt(z.rejected)+0.5*z.chosen.eq(z.rejected))
        z['hybrid']=np.where(z.review,z.published,z.scalar)
        z['arm']=arm
        frames.append(z.reset_index())
    return pd.concat(frames)
if __name__=='__main__':
    broad().to_csv(HERE/'scores.csv',index=False)
    f=finance(); r=reward()
    f.to_csv(HERE/'finance_pairs.csv',index=False);r.to_csv(HERE/'reward_pairs.csv',index=False)
    result={}
    for key,z,baseline in [('BFF',f,'direct'),*((f'RewardBench / {a}',g,'published') for a,g in r.groupby('arm'))]:
        for label,sub in [('All',z),*z.groupby('category' if key=='BFF' else 'subset')]:
            result[key+' / '+label]=dict(n=len(sub),**sub[['review','scalar',baseline,'hybrid']].mean().to_dict(),
                gain_over_scalar=(sub.hybrid-sub.scalar).mean(),scalar_ci=interval(sub,sub.hybrid-sub.scalar),
                delta=sub.hybrid.mean()-sub[baseline].mean(),ci=interval(sub,sub.hybrid-sub[baseline]))
    (HERE/'comparisons.json').write_text(json.dumps(result,indent=2))

    weak=finance('qwen3.5-4b')
    assert weak[['pair_id','group','category']].equals(f[['pair_id','group','category']])
    weak.to_csv(HERE/'finance_4b_pairs.csv',index=False)
    summary=dict(n=len(weak),reviewed=int(weak.review.sum()),**weak[['scalar','direct','hybrid']].mean().to_dict())
    for key in ['scalar','direct']:
        diff=weak.hybrid-weak[key]
        summary['vs_'+key]=dict(delta=diff.mean(),ci=interval(weak,diff))
    extra=(weak.hybrid-weak.direct)-(f.hybrid-f.direct)
    summary['extra_gain_vs_9b_over_direct']=dict(delta=extra.mean(),ci=interval(weak,extra))
    (HERE/'finance_4b.json').write_text(json.dumps(summary,indent=2))
