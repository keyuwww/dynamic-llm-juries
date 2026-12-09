"""Inventory public FinQA split overlaps. No model outputs or new split selection."""
import json,sys,hashlib,itertools
from pathlib import Path
H=Path(__file__).resolve().parent;sys.path.insert(0,str(H))
from eligibility import canon
D=H/'finqa_transfer/data';sets={}
def context(x):
    return canon('\n'.join(x['pre_text'])+'\n'+json.dumps(x.get('table_ori',x['table']),ensure_ascii=False)+'\n'+'\n'.join(x['post_text']))
def hash_text(s):return hashlib.sha256(s.encode()).hexdigest()
for split in ['train','dev','test']:
    raw=(D/(split+'.json')).read_bytes();rows=json.loads(raw)
    sets[split]=dict(rows=rows,sha256=hashlib.sha256(raw).hexdigest(),ids={x['id'] for x in rows},companies={x['id'].split('/')[0] for x in rows},reports={'/'.join(x['id'].split('/')[:2]) for x in rows},questions={canon(x['qa']['question']) for x in rows},contexts={hash_text(context(x)) for x in rows},full_inputs={hash_text(context(x)+'\n'+canon(x['qa']['question'])) for x in rows})
summaries=[dict(split=k,records=len(v['rows']),unique_ids=len(v['ids']),company_prefixes=len(v['companies']),company_year_groups=len(v['reports']),sha256=v['sha256']) for k,v in sets.items()]
pairs=[]
for left,right in itertools.combinations(sets,2):
    a,b=sets[left],sets[right]
    shared=a['reports']&b['reports'];firms=a['companies']&b['companies']
    pairs.append(dict(left=left,right=right,exact_id_overlap=len(a['ids']&b['ids']),company_prefix_overlap=len(firms),company_year_overlap=len(shared),canonical_short_question_overlap=len(a['questions']&b['questions']),exact_context_hash_overlap=len(a['contexts']&b['contexts']),exact_full_input_hash_overlap=len(a['full_inputs']&b['full_inputs']),right_records_from_left_company=sum(x['id'].split('/')[0] in a['companies'] for x in b['rows']),right_records_from_left_company_year=sum('/'.join(x['id'].split('/')[:2]) in a['reports'] for x in b['rows']),right_records_with_exact_left_context=sum(hash_text(context(x)) in a['contexts'] for x in b['rows'])))
eligible=json.loads((H/'planning/eligible_source_inventory.json').read_text());remaining=set(eligible['remaining_eligible_company_counts'])
train_pool=[x for x in sets['train']['rows'] if x['id'].split('/')[0] not in remaining]
out=dict(status='Pinned public-source metadata audit; no model calls, no new partition selected and no old score changed',new_api_calls=0,new_api_cost=0,source_commit='0f16e2867befa6840783e58be38c9efb9229d742',splits=summaries,pairwise_overlaps=pairs,
         training_records_if_all83_remaining_eligible_companies_are_held_out=len(train_pool),training_company_prefixes_in_that_scenario=len({x['id'].split('/')[0] for x in train_pool}),
         implications=['Official question splits and company-held-out domain transfer are different claims','Group all related report/company records before training/search/calibration/outer testing when claiming that source generalization','Existing sprint adapters were not trained on these downloaded FinQA train/dev files; this audit concerns future plans',
                       'Short-question matches can be generic templates attached to different contexts; report them separately from full-input hashes',
                       'Company/year prefixes are source metadata, not a resolved legal-issuer/alias ontology; public pretraining exposure remains possible'])
(H/'planning/official_split_audit.json').write_text(json.dumps(out,indent=2)+'\n')
print(json.dumps(out,indent=2))
