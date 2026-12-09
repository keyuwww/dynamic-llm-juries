"""Validate the lean canonical Parquet release without creating duplicate exports."""
from collections import Counter, defaultdict
from pathlib import Path
import hashlib, json
import pyarrow.parquet as pq

ROOT=Path(__file__).resolve().parent.parent
TABLES=ROOT/'final/tables'
manifest=json.loads((ROOT/'audit/MANIFEST.json').read_text())
for rel,digest in manifest['file_sha256'].items():
    assert hashlib.sha256((ROOT/rel).read_bytes()).hexdigest()==digest,rel
expected={'questions_annotated':160,'responses_with_human_outcomes':960,
          'human_annotations_preserved':2880,'model_capability_summaries':1842,
          'model_accuracy_comparison':6,'answering_rescue_pairs':36,
          'annotation_audit_log':37,'composite_score_sensitivity':160}
assert {p.name for p in TABLES.iterdir()}=={name+'.parquet' for name in expected}, 'Unexpected table copy'
data={name:pq.read_table(TABLES/(name+'.parquet')).to_pylist() for name in expected}
assert {name:len(rows) for name,rows in data.items()}==expected
qmap={q['question_key']:q for q in data['questions_annotated']}
rmap={r['response_key']:r for r in data['responses_with_human_outcomes']}
assert len(qmap)==160 and len(rmap)==960
dims=['knowledge','numerical_execution','rule_application','information_integration','conversation_dependence']
for q in qmap.values():
    scores=[q[d+'_0_3'] for d in dims]
    assert all(isinstance(v,int) and 0<=v<=3 for v in scores)
    assert sum(scores)==q['demand_sum_0_15']
    assert q['overall_difficulty_1_5']==min(5,(sum(scores)+2)//3 or 1)
votes=defaultdict(list)
for vote in data['human_annotations_preserved']:
    assert vote['response_key'] in rmap
    votes[vote['response_key']].append(vote)
for key,r in rmap.items():
    q=qmap[r['question_key']]
    assert r['uid']==q['uid'] and r['turn']==q['turn'] and r['question']==q['question']
    assert r['proposed_split']==q['proposed_split']
    assert all(r[d+'_0_3']==q[d+'_0_3'] for d in dims)
    v=votes[key]; assert len(v)==3 and {x['annotation_ordinal'] for x in v}=={1,2,3}
    counts=Counter(x['original_label'] for x in v)
    label=next((label for label,n in counts.items() if n>=2),'No majority')
    assert label==r['human_majority_label']
    correct=(label=='Correct') if label in ['Correct','Incorrect'] else None
    assert r['human_correct_binary'] is correct
    assert r['binary_consensus_available']==(correct is not None)
assert sum(not r['comparable_to_question_annotation'] for r in rmap.values())==12
assert sum(r['binary_consensus_available'] for r in rmap.values())==808
assert all(len({q['proposed_split'] for q in qmap.values() if q['uid']==uid})==1 for uid in {q['uid'] for q in qmap.values()})
for s in data['model_capability_summaries']:
    rs=[r for r in rmap.values() if r['model']==s['model'] and r['comparable_to_question_annotation']
        and (s['evaluation_subset']=='all_descriptive' or r['proposed_split']==s['evaluation_subset'])]
    if s['feature']!='overall':
        rs=[r for r in rs if s['value'] in map(str,r['task_tags'])] if s['feature']=='task_tags' else [r for r in rs if str(r[s['feature']])==s['value']]
    assert len(rs)==s['response_count']
    assert sum(r['human_correct_binary'] is True for r in rs)==s['correct_count']
    assert sum(r['binary_consensus_available'] for r in rs)==s['binary_consensus_count']
domain={}
for s in data['model_capability_summaries']:
    if s['feature']=='primary_domain' and s['evaluation_subset']=='all_descriptive':
        domain.setdefault(s['value'],set()).add(s['response_count'])
assert all(len(v)==1 for v in domain.values()) and sum(next(iter(v)) for v in domain.values())==158
result=dict(status='passed',canonical_format='Parquet only',table_row_counts=expected,
            canonical_hashes_verified=True,vote_aggregation_and_question_joins_verified=True,
            model_capability_counts_recomputed=True,fixed_domain_denominators_verified=True,
            independent_human_annotation_validation=False,
            note='Validates preserved canonical records; original source-download rebuild and three-format checks are archived.')
(ROOT/'audit/VALIDATION.json').write_text(json.dumps(result,indent=2)+'\n')
print(json.dumps(result,indent=2))
