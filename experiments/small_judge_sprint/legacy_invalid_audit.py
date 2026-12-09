"""Audit invalid historical judge outputs without rewriting any prior scores.

Use the same last-record cache semantics and shared labeled-item subset as the
original router. Exact standalone A/B recovery is a separately labeled diagnostic.
"""
import json,sys,re,collections,hashlib
from pathlib import Path
H=Path(__file__).resolve().parent;ROOT=H.parents[1];sys.path.insert(0,str(ROOT/'experiments/llm_mediated_router'));from run import load_data,JUDGES,PATHS
O=H/'legacy_invalid';O.mkdir(exist_ok=True);records=[];summaries=[];examples=[];sources={}
for bench,path in PATHS.items():
    p=ROOT/path;latest={};total_rows=0
    for r in map(json.loads,p.open()):
        if r['condition']=='none' and r['judge'] in JUDGES:latest[(r['item_id'],r['judge'])]=r;total_rows+=1
    data=load_data(bench);sources[bench]=dict(path=path,sha256=hashlib.sha256(p.read_bytes()).hexdigest(),raw_none_rows=total_rows,latest_none_rows=len(latest),shared_labeled_items=len(data))
    for item in data:
        for judge in JUDGES:
            r=latest[(item['key'],judge)];text=(r.get('raw') or [''])[0];valid=bool(r['n_parsed']);category='valid'
            if not valid:
                if not text.strip():category='empty_rendered_text'
                elif r['n_out']>=4096:category='at_4096_budget_without_parsed_verdict'
                elif re.fullmatch(r'[AB]',text.strip()):category='standalone_label_without_required_marker'
                elif re.search(r'VERDICT:\s*Tie\b',text,re.I):category='explicit_tie_outside_binary_contract'
                elif re.search(r'(?:can[’\']?t|cannot) help with that',text,re.I):category='refusal_without_verdict'
                elif re.search(r'Response\s+[AB]\s+is\s+the\s+better',text,re.I):category='narrative_preference_without_marker'
                else:category='other_unparsed_text'
            recovered=None
            if category=='standalone_label_without_required_marker':recovered=int(text.strip()=='A')
            record=dict(bench=bench,item_key=item['key'],judge=judge,gold=item['gold'],original_valid=valid,original_correct=valid and item['judges'][judge]['verdict']==item['gold'],category=category,n_out=r['n_out'],raw_text_length=len(text),clean=r.get('clean'),standalone_recovered_pred=recovered,standalone_recovered_correct=recovered==item['gold'] if recovered is not None else None,historical_recorded_cost=r.get('cost',0))
            records.append(record)
            if not valid and len([e for e in examples if e['category']==category])<2:examples.append(dict(**record,excerpt=text[-400:]))
    for judge in JUDGES:
        z=[x for x in records if x['bench']==bench and x['judge']==judge];bad=[x for x in z if not x['original_valid']];rec=[x for x in bad if x['standalone_recovered_pred'] is not None]
        summaries.append(dict(bench=bench,judge=judge,n=len(z),invalid=len(bad),categories=dict(collections.Counter(x['category'] for x in bad)),original_accuracy=sum(x['original_correct'] for x in z)/len(z),posthoc_standalone_only_accuracy=(sum(x['original_correct'] for x in z)+sum(x['standalone_recovered_correct'] for x in rec))/len(z),recovered_presentations=len(rec),recovered_correct=sum(x['standalone_recovered_correct'] for x in rec)))
result=dict(status='Post-hoc zero-call audit of legacy output contracts; no original records or primary scores changed',new_api_calls=0,new_api_cost=0,sources=sources,conditions=summaries,total_invalid=sum(not x['original_valid'] for x in records),category_counts=dict(collections.Counter(x['category'] for x in records if not x['original_valid'])),examples=examples,limitations=['At-budget observations do not by themselves prove the original stop reason; legacy records do not retain the full token stream/termination metadata','Empty rendered text cannot be diagnosed as a tool request from these legacy records alone','Standalone-label recovery changes the parsing contract and is an exploratory sensitivity, not a replacement score','Explicit ties and refusals are not silently converted into forced A/B preferences','Operational validity of one-token conditional scoring, complete JSON and native reasoning are different contracts'])
(O/'metrics.json').write_text(json.dumps(result,indent=2));(O/'item_audit.jsonl').write_text(''.join(json.dumps(x)+'\n' for x in records));print(json.dumps({k:result[k] for k in ['sources','total_invalid','category_counts']},indent=2));print(json.dumps([x for x in summaries if x['recovered_presentations']],indent=2))
