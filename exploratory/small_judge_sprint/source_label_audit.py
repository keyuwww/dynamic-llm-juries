"""Targeted, provenance-preserving audit of a development-only portfolio discrepancy.
No source labels are changed. This does not estimate dataset-wide error prevalence.
"""
import json,hashlib,sys
from pathlib import Path
from decimal import Decimal as D
import pyarrow.ipc as ipc,pandas as pd
H=Path(__file__).parent;sys.path.insert(0,str(H));from eligibility import frame
O=H/'source_label_audit';O.mkdir(exist_ok=True)
def source(dataset):
 p=next(Path('/Users/jjl/.cache/huggingface/datasets').glob('kensho___'+dataset+'/default/0.0.0/*/*-train.arrow'));return p,ipc.open_stream(p.open('rb')).read_all().to_pandas()
p,raw=source('verdicts_pairwise');q,absraw=source('verdicts');selected=raw[(raw.qid=='2245e388')&(raw.turn==1)&(((raw.model_a=='gpt-4o')&(raw.model_b=='llama-3.3-70b'))|((raw.model_a=='llama-3.3-70b')&(raw.model_b=='phi-4')))];assert len(selected)==2
initial=sum(map(D,['153','562','125']));final=sum(map(D,['190','590','124']));price=(final-initial)/initial;assert initial==840 and final==904 and round(price*100,2)==D('7.62')
rows=[]
for r in selected.to_dict('records'):
 correct_model='llama-3.3-70b';assert r['winner']!=correct_model;pid=f"{r['qid']}-t{r['turn']}-{r['model_a']}-vs-{r['model_b']}";rows.append(dict(pair_id=pid,qid=r['qid'],turn=r['turn'],source_winner=r['winner'],audited_preferred_model=correct_model,reason='One-share initial portfolio value 840, final value904; price return7.619%. Llama self-corrects and ends7.62%; the source winner ends9.45/9.46% from equally averaging percentage returns.',response_a_sha256=hashlib.sha256(r['model_a_response'].encode()).hexdigest(),response_b_sha256=hashlib.sha256(r['model_b_response'].encode()).hexdigest(),response_a=r['model_a_response'],response_b=r['model_b_response'],expert_reference=r['ref_answer']))
rawvotes=absraw[(absraw.qid=='2245e388')&(absraw.turn==1)&absraw.model.isin(['gpt-4o','llama-3.3-70b','phi-4'])].groupby(['model','label']).size().to_dict();votes=[dict(model=k[0],label=k[1],count=int(v)) for k,v in rawvotes.items()]
fast=frame(pd.read_json(H/'calibration/topk_validation.jsonl',lines=True));natural=frame(pd.read_json(H/'distillation/validation_predictions.jsonl',lines=True));s=fast[(fast.bench=='bffpair')&(fast.model=='topk_choice_only_expanded_ep1')];base=fast[(fast.bench=='bffpair')&(fast.model=='topk_base4b')];large=natural[(natural.bench=='bffpair')&(natural.model=='gpt-oss-120b')&(natural['mode']=='normal')];sensitivity=[]
for name,d in [('base4b',base),('choice_student',s),('large120b',large)]:
 for subset,z in [('all_official',d),('without_portfolio_family',d[d.group!='2245e388'])]:sensitivity.append(dict(model=name,subset=subset,n=len(z),groups=z.group.nunique(),official_agreement=float(z.correct.mean())))
# Only the two explicitly reviewed pairs get an auxiliary factual comparison.
manual={r['pair_id']:r['audited_preferred_model'] for r in rows};local=pd.read_pickle(H.parents[1]/'experiments/cross_benchmark/data/bffpair_items.pkl');details=[]
for x in local[local.pair_id.isin(manual)].to_dict('records'):
 # The pair identifier records model_a-vs-model_b; order0 is original ab.
 source_row=next(r for r in selected.to_dict('records') if f"{r['qid']}-t{r['turn']}-{r['model_a']}-vs-{r['model_b']}"==x['pair_id']);audited=int((source_row['model_a'] if x['order']==0 else source_row['model_b'])==manual[x['pair_id']]);assert audited!=int(x['gold']);details.append(dict(item_key=x['key'],pair_id=x['pair_id'],official_gold=int(x['gold']),audited_gold=audited,review_status='single-agent arithmetic audit; independent domain adjudication recommended'))
output=dict(group='2245e388',phase='development only',selection='Triggered by apparent repair of all eight cached judges; enriched sample, no prevalence estimate',arithmetic=dict(initial=str(initial),final=str(final),price_return=str(price)),source_hashes={str(p):hashlib.sha256(p.read_bytes()).hexdigest(),str(q):hashlib.sha256(q.read_bytes()).hexdigest()},pairs=rows,original_absolute_votes=votes,official_label_preserved=True,primary_protocol_unchanged=True,sensitivity=sensitivity,auxiliary_item_labels=details,limits=['Single-agent audit, not independently reviewed annotation replacement','Family exclusion is a post hoc sensitivity, not a new primary benchmark','Two reviewed pairs do not imply that every portfolio pair has a unique defensible preference'])
(O/'audit.json').write_text(json.dumps(output,indent=2));print(pd.DataFrame(sensitivity).to_string(index=False));print('Source discrepancy saved; original labels unchanged')
