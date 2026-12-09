"""Adversarial curation checks, not additional LLM evaluations."""
import runpy,contextlib,io,json
from pathlib import Path
H=Path(__file__).resolve().parent
# The source script is an offline deterministic corpus builder. Loading its
# namespace regenerates the corpus but never calls inference or training.
with contextlib.redirect_stdout(io.StringIO()):g=runpy.run_path(str(H/'correction_corpus.py'))
cert=g['symbolic_certificate'];rounded=g['rounded']
question='Stock X starts at $8 and ends at $12. Stock Y starts at $16 and ends at $24. Stock Z starts at $32 and ends at $48.'
x=dict(question=question,regime='one_share')
canonical='((12+24+48)-(8+16+32))/(8+16+32)*100'
equal_dollars='((12-8)/8+(24-16)/16+(48-32)/32)/3*100'
assert rounded(canonical)==rounded(equal_dollars)==50
fixtures=[
 ('canonical source formula',canonical,x,True),
 ('algebraic equivalent','(12+24+48)/(8+16+32)*100-100',x,True),
 ('equivalent with negative divisor','((8+16+32)-(12+24+48))/(-(8+16+32))*100',x,True),
 ('coincidentally correct wrong-allocation formula',equal_dollars,x,False),
 ('copied correct candidate constant','50',x,False),
 ('removable pole not safe for all positive prices',canonical+'*((12-8)/(12-8))',x,False),
 ('unknown structural literal cancellation',canonical+'+2-2',x,False),
 ('correct equal-dollar target',equal_dollars,dict(x,regime='equal_dollars'),True),
 ('repeated source-price ambiguity','((12+24+48)-(8+16+24))/(8+16+24)*100',dict(x,question=question.replace('starts at $32','starts at $24')),False),
]
results=[]
for name,expression,item,expected in fixtures:
    result=cert(expression,item);assert result['certified']==expected,(name,result)
    results.append(dict(case=name,expected=expected,**result))
out=dict(status='Nine local symbolic-curation fixtures pass; zero new model calls',new_api_calls=0,fixture_count=len(results),failures=0,fixtures=results,
         lesson='A wrong allocation formula can give the same point result when all stocks have equal returns. Numeric equality alone is insufficient process-target verification. Conservative rejection is not always a semantic error.')
(H/'correction_corpus/certification_audit.json').write_text(json.dumps(out,indent=2)+'\n');print(json.dumps(out,indent=2))
