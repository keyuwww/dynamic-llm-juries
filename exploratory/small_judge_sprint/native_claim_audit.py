"""Single-agent post-primary checks of a few explicit numerical claims.

Verifies subclaims, not complete answer quality or the source pairwise preference.
Original source labels remain unchanged. No model calls.
"""
import json,hashlib,sys
from pathlib import Path
from decimal import Decimal as D,ROUND_HALF_UP
H=Path(__file__).parent;sys.path.insert(0,str(H));from cashflow_operators import discounted_payback
O=H/'cashflow_operators';f=json.loads((H/'primary/freeze.json').read_text());xs={x['key']:x for x in f['items']};rows=[]
phi=xs['337b80f8-t2-phi-4-vs-qwen2.5-7b|ab'];llama=xs['337b80f8-t2-llama-3.3-70b-vs-qwen2.5-7b|ab'];q=discounted_payback(initial=500000,first_cashflow=100000,growth_percent=7,discount_percent=3,periods=6)
claims=[(phi,'a','phi-4','Year-two discounted cash flow','100,922.33',D(107000)/(D('1.03')**2),'100922.33','Discount end-year107000 at3% for two years.'),(phi,'a','phi-4','Final fractional-year payback','4.78',q['interpolated_years'],'4.78','Linear interpolation within the recovery year; checks this final number only.'),(phi,'b','qwen2.5-7b','Year-four nominal cash flow','122,154.30',D(114490)*D('1.07'),'122154.30','Compound the year-three cash flow114490 by7%.'),(llama,'a','llama-3.3-70b','Year-four nominal cash flow','122,623',D(114490)*D('1.07'),'122623','Compound the year-three cash flow114490 by7%.')]
for x,side,model,claim,needle,value,stated,assumption in claims:
    text=x[side];offset=text.index(needle);expected=value.quantize(D('.01'),rounding=ROUND_HALF_UP);reported=D(stated).quantize(D('.01'));rows.append(dict(item_key=x['key'],source_group=x['group'],response_side=side,response_model=model,claim=claim,reported=str(reported),verified=str(expected),matches_to_two_decimals=reported==expected,assumptions=assumption,evidence_literal=needle,evidence_offset=offset,response_sha256=hashlib.sha256(text.encode()).hexdigest(),original_pair_gold=x['gold'],pair_preference_adjudicated=False))
assert rows[0]['matches_to_two_decimals'] is False and rows[1]['matches_to_two_decimals'] is True
r=dict(status='Targeted single-agent numerical subclaim audit, not independent expert adjudication or label-noise prevalence estimate',selection='Post-primary inspection of one payback question family; deliberately selected examples, not a random sample',new_api_calls=0,new_api_cost=0,original_labels_changed=False,claims=rows,conclusion='A rounded final number can be correct while intermediate calculations are wrong. Outcome-filtered self-training should not automatically certify all trajectory steps.',limitations=['One source family, four subclaims','Fractional payback and end-year recovery are different stated conventions','A relative preference can compare two flawed answers; these checks do not relabel the pairwise winner'])
(O/'native_claim_audit.json').write_text(json.dumps(r,indent=2));print(json.dumps(rows,indent=2))
