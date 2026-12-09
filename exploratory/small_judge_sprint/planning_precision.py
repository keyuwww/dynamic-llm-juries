"""Prospective precision/call-cost scenarios, not a funded or executed experiment."""
import json,math,sys
from pathlib import Path
from scipy.stats import norm
H=Path(__file__).parent;O=H/'planning';O.mkdir(exist_ok=True)
fq={x['model']:x for x in json.loads((H/'finqa_transfer/metrics.json').read_text())['conditions']};conditions=['base4b_calculation512','finance_student_calculation512','gpt20_native_2048','gpt120_native_2048'];unit=sum(fq[k]['cost_per1000'] for k in conditions)/1000
budget=[dict(independent_source_questions=n,models=4,answer_orders=2,calls=n*8,token_cost_like_finqa_probe=n*2*unit,cost_if_lengths_five_times_larger=n*2*unit*5) for n in [50,100,300,1000,2500]]
power=[]
for margin in [.02,.05,.10]:
    for discordance in [.05,.1,.2]:
        # One binary paired correctness outcome per independent source, true gap0.
        n=math.ceil((norm.ppf(.975)+norm.ppf(.9))**2*discordance/margin**2)
        power.append(dict(noninferiority_margin=margin,source_level_discordance=discordance,nominal_power=.9,one_sided_alpha=.025,assumed_true_accuracy_gap=0,approximate_independent_sources=n))
data=json.loads((H/'finqa_transfer/data/test.json').read_text());m=json.loads((H/'finqa_transfer/manifest.json').read_text());firms={x['id'].split('/')[0] for x in data};reports={'/'.join(x['id'].split('/')[:2]) for x in data};usedreports={x['document_group'] for x in m['selected']};usedfirms={x.split('/')[0] for x in usedreports}
source=dict(test_records=len(data),company_report_year_groups=len(reports),companies=len(firms),probe_report_groups=len(usedreports),probe_companies=len(usedfirms),remaining_report_groups=len(reports-usedreports),remaining_companies=len(firms-usedfirms),interpretation='Metadata inventory, not a promise that every remaining record is eligible, independent, uncontaminated or untouched by prior publications.')
zero=[dict(independent_cases=n,failures=0,one_sided_confidence=.95,exact_binomial_upper_failure_rate=1-.05**(1/n)) for n in [16,50,100,300,1000]]
r=dict(status='Planning scenarios only; no new study or future budget committed',cost_scenarios=budget,power_scenarios=power,zero_error_bounds=zero,finqa_local_inventory=source,source_conditions_for_cost=conditions,assumptions=['Four observed inference configurations and both orders, using the16-source probe mean token lengths and rates','Training, search, tools, storage, human review and engineering excluded from these future token-only scenarios','Normal paired-binary power approximation with true gap0, one prespecified comparator and independent sources; actual grouped design may need more data','Two answer orders and repeated seeds do not double independent source count','Zero-error binomial examples assume a fixed prospectively specified method and independent identically distributed cases; they do not certify the post-hoc bridge'])
(O/'precision_and_cost.json').write_text(json.dumps(r,indent=2));print(json.dumps(r,indent=2))
