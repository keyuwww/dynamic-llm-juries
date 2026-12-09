"""Freeze a tiny out-of-domain diagnostic without choosing items by outcomes."""
import json,pickle,hashlib,random,re
from pathlib import Path
import pandas as pd
H=Path(__file__).parent;O=H/'external_transfer';O.mkdir(exist_ok=True);ROOT=H.parents[1]
def canon(x):return re.sub(r'\s+',' ',x.lower()).strip()
if (O/'manifest.json').exists():raise SystemExit('Frozen manifest already exists')
trainkeys={json.loads(x)['item_key'] for x in (H/'distillation/labels_expanded.jsonl').open()}
seen=set()
for b in ['bffpair','alpacafarm']:
 d=pd.read_pickle(ROOT/f'experiments/cross_benchmark/data/{b}_items.pkl');seen|={canon(x) for x in d[d.key.isin(trainkeys)].question}
out=dict(seed=91373,models=['base4b','choice_only_expanded_ep1'],primary=False,selection='16 groups per benchmark, sorted then seeded shuffle; one random pair per group, both orders; exclude exact canonical training question matches; no outcome filtering',items=[],sources={},exclusions={})
for b in ['judgebench','mtbhuman']:
 p=ROOT/f'experiments/cross_benchmark/data/{b}_items.pkl';d=pd.read_pickle(p);out['sources'][str(p.relative_to(ROOT))]=hashlib.sha256(p.read_bytes()).hexdigest();good=d[(~d.skip.fillna(False))&d.gold.notna()].copy();bad=good.question.map(canon).isin(seen);out['exclusions'][b]=dict(canonical_training_overlap_presentations=int(bad.sum()));good=good[~bad];groups=sorted(good.group.unique());rng=random.Random(out['seed']);rng.shuffle(groups)
 for g in groups[:16]:
  z=good[good.group==g];pairs=sorted(z.pair_id.unique());pid=rng.choice(pairs);z=z[z.pair_id==pid];assert len(z)==2 and set(z.order)=={0,1}
  for r in z.to_dict('records'):out['items'].append(dict(bench=b,key=r['key'],group=r['group'],pair_id=r['pair_id'],order=int(r['order']),category=r['category'],question=r['question'],a=r['resp_a'],b=r['resp_b'],gold=int(r['gold'])))
(O/'manifest.json').write_text(json.dumps(out,indent=2));print({b:sum(x['bench']==b for x in out['items']) for b in ['judgebench','mtbhuman']})
