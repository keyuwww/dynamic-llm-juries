"""Expand supervision using every locally cached group outside fixed validation/test."""
import json,sys
from pathlib import Path
HERE=Path(__file__).resolve().parent;ROOT=HERE.parents[1];sys.path.insert(0,str(ROOT/'experiments/llm_mediated_router'))
from run import load_data
m=json.loads((HERE/'manifest.json').read_text());source=json.loads(next((HERE/'distillation/labels_matched.jsonl').open()));system=source['messages'][0]['content'];rows=[];groups={}
for b in ['bffpair','alpacafarm']:
 forbidden=set(m['sources'][b]['val_groups'])|set(m['sources'][b]['test_groups']);data=[x for x in load_data(b) if x['group'] not in forbidden];groups[b]=sorted({x['group'] for x in data});assert not set(groups[b])&forbidden
 for x in data:rows.append(dict(bench=b,item_key=x['key'],group=x['group'],messages=[dict(role='system',content=system),dict(role='user',content='QUESTION\n'+x['question']+'\nRESPONSE A\n'+x['a']+'\nRESPONSE B\n'+x['b'])],target=json.dumps({'final_decision':'A' if x['gold'] else 'B','rationale':''})))
(HERE/'distillation/labels_expanded.jsonl').write_text(''.join(json.dumps(x,ensure_ascii=False)+'\n' for x in rows));(HERE/'distillation/expanded_manifest.json').write_text(json.dumps(dict(n=len(rows),groups=groups,val_test_excluded=True,source='all existing cached items outside fixed sprint validation/test groups',teacher_filter=False),indent=2));print({'examples':len(rows),'groups':{b:len(g) for b,g in groups.items()}})
