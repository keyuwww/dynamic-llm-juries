"""Canonical-question overlap exclusion layered on immutable original split manifest.
Never uses outcomes to choose exclusions. All Alpaca pairs sharing an instruction cluster together.
"""
import json,re,hashlib
from pathlib import Path
H=Path(__file__).parent
def canon(s):return re.sub(r'\s+',' ',s.lower()).strip()
def build():
 import pandas as pd
 m=json.loads((H/'manifest.json').read_text());training=[json.loads(x) for x in (H/'distillation/labels_expanded.jsonl').open()];trainkeys={x['item_key'] for x in training};out=dict(reason='Disjoint pair IDs did not guarantee disjoint instructions. Exclude any fixed evaluation question seen in expanded training; additionally exclude test questions seen in full original validation. This was done before any locked-test scoring.',manifest_sha256=hashlib.sha256((H/'manifest.json').read_bytes()).hexdigest(),parts={},group_by_key={},counts={})
 for b in ['bffpair','alpacafarm']:
  d=pd.read_pickle(H.parents[1]/'experiments/cross_benchmark/data'/f'{b}_items.pkl');trainq={canon(x) for x in d[d.key.isin(trainkeys)].question};valq={canon(x['question']) for x in m['parts'][b+'/val']}
  for phase in ['val','test']:
   data=m['parts'][b+'/'+phase];kept=[x for x in data if canon(x['question']) not in trainq and (phase!='test' or canon(x['question']) not in valq)];out['parts'][b+'/'+phase]=[x['key'] for x in kept]
   for x in data:out['group_by_key'][x['key']]='instruction-'+hashlib.sha256(canon(x['question']).encode()).hexdigest()[:16] if b=='alpacafarm' else x['group']
   out['counts'][b+'/'+phase]=dict(original_n=len(data),retained_n=len(kept),original_pair_groups=len({x['group'] for x in data}),retained_pair_groups=len({x['group'] for x in kept}),retained_independent_groups=len({out['group_by_key'][x['key']] for x in kept}))
 (H/'evaluation_eligibility.json').write_text(json.dumps(out,indent=2));print(json.dumps(out['counts'],indent=2))
def items(manifest,bench,phase='val'):
 e=json.loads((H/'evaluation_eligibility.json').read_text());allowed=set(e['parts'][bench+'/'+phase]);return [dict(x,group=e['group_by_key'][x['key']]) for x in manifest['parts'][bench+'/'+phase] if x['key'] in allowed]
def frame(df):
 e=json.loads((H/'evaluation_eligibility.json').read_text());allowed=set(k for part,keys in e['parts'].items() if part.endswith('/val') for k in keys);d=df[df.item_key.isin(allowed)].copy();d['group']=d.item_key.map(e['group_by_key']);return d
if __name__=='__main__':build()
