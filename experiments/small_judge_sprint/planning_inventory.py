"""Eligibility census for future transfer work. No new sample or outputs selected."""
import json,sys,re,collections,hashlib
from pathlib import Path
from decimal import Decimal as D,ROUND_HALF_UP
H=Path(__file__).resolve().parent;sys.path.insert(0,str(H))
from prepare_finqa_transfer import execute
from eligibility import canon
raw=H/'finqa_transfer/data/test.json';data=json.loads(raw.read_text());old=json.loads((H/'finqa_transfer/manifest.json').read_text())
known=set()
for p in ['manifest.json','finance_cv/manifest.json']:
    for xs in json.loads((H/p).read_text())['parts'].values():known|={canon(x['question']) for x in xs}
used_companies={x['document_group'].split('/')[0] for x in old['selected']}
eligible=[];reject=collections.Counter()
for x in data:
    qa=x['qa'];answer=str(qa.get('answer','')).strip().replace(',','').replace('$','').replace(' ','')
    if not re.fullmatch(r'-?\d+(?:\.\d+)?%?',answer):reject['nonnumeric_or_empty_answer']+=1;continue
    if canon(qa['question']) in known:reject['exact_local_question_overlap']+=1;continue
    try:
        result,steps=execute(qa['program']);provided=D(str(qa['exe_ans']))
        assert abs(result-provided)<=max(D('.0001'),abs(result)*D('.00001'))
        mult=D(100) if answer.endswith('%') else D(1);parsed=D(answer.rstrip('%'))
        digits=len(answer.rstrip('%').split('.')[1]) if '.' in answer else 0
        assert abs(result*mult-parsed)<=D('.5')*(D(10)**(-digits))+max(D('.00001'),abs(parsed)*D('.00001'))
        value=result*mult;assert abs(value)>=D('.01')
        precision=D('.000001') if abs(value)<D('.05') else D('.01')
        assert value.quantize(precision,rounding=ROUND_HALF_UP)!=(value*D('1.1')).quantize(precision,rounding=ROUND_HALF_UP)
    except (AssertionError,ValueError,ArithmeticError,IndexError):reject['unsupported_or_inconsistent_program_answer']+=1;continue
    eligible.append(dict(source_id=x['id'],company=x['id'].split('/')[0],report='/'.join(x['id'].split('/')[:2]),steps=steps))
assert len(eligible)==old['eligible'] and dict(reject)==old['rejections']
remaining=[x for x in eligible if x['company'] not in used_companies]
companies=collections.Counter(x['company'] for x in remaining)
out=dict(status='Metadata/eligibility census only; no new evaluation set frozen, no new outputs requested',new_api_calls=0,new_api_cost=0,
         source_sha256=hashlib.sha256(raw.read_bytes()).hexdigest(),total_records=len(data),eligible_records=len(eligible),rejections=dict(reject),
         companies_with_eligible_records=len({x['company'] for x in eligible}),probe_companies=len(used_companies),
         eligible_records_excluding_all_probe_companies=len(remaining),eligible_report_groups_excluding_probe_companies=len({x['report'] for x in remaining}),eligible_companies_excluding_probe_companies=len(companies),
         remaining_eligible_company_counts=dict(sorted(companies.items())),
         remaining_program_step_counts=dict(sorted(collections.Counter(x['steps'] for x in remaining).items())),
         minimum_eligible_records_per_remaining_company=min(companies.values()),maximum_eligible_records_per_remaining_company=max(companies.values()),
         limitations=['Eligibility reuses the documented scalar/program consistency filter, not an independent validation of the source question or answer',
                      'Excluding all probe companies is stronger than excluding only used report years; cross-dataset issuer overlap still needs auditing',
                      'Official train/development source overlaps are recorded separately in planning/official_split_audit.json',
                      'No random source sample or outer-test manifest is selected; future train/search/calibration/test partitions remain to be frozen',
                      'Public-source pretraining contamination remains possible; metadata-disjoint is not globally untouched'])
(H/'planning/eligible_source_inventory.json').write_text(json.dumps(out,indent=2)+'\n')
print(json.dumps({k:v for k,v in out.items() if k not in ['remaining_eligible_company_counts','limitations']},indent=2))
