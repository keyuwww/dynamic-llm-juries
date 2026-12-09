"""Curate checked corrections of saved student rollouts. No inference or training.

This is a dataset-building proof of concept, not an on-policy optimization run.
Every source has already been inspected; none is a new untouched evaluation set.
"""
import json, hashlib, sys, collections, re, ast
from pathlib import Path
from fractions import Fraction as F
from decimal import Decimal as D, ROUND_HALF_UP
import sympy as sp

H = Path(__file__).resolve().parent
sys.path.insert(0, str(H))
from procedure_tools import rounded

O = H / 'correction_corpus'
O.mkdir(exist_ok=True)
manifest = json.loads((H / 'procedure_control/manifest.json').read_text())
items = {x['key']: x for x in manifest['items']}
rows = [json.loads(s) for s in (H / 'procedure_control/predictions.jsonl').open()]
needed = {x['call_hash'] for x in rows}
calls = {r['hash']: r for r in map(json.loads, (H / 'inference/calls.jsonl').open()) if r['hash'] in needed}
assert len(rows) == len(calls) == 192

def quant(x):
    return D(str(x)).quantize(D('.01'), rounding=ROUND_HALF_UP)

def independent_target(item):
    # Independent Fraction implementation; do not trust a generated program alone.
    triples = re.findall(r'Stock ([XYZ]) starts at \$(\d+) and ends at \$(\d+)\.', item['question'])
    assert len(triples) == 3 and [x[0] for x in triples] == ['X', 'Y', 'Z']
    starts = [F(a) for _, a, _ in triples]
    ends = [F(b) for _, _, b in triples]
    if item['regime'] == 'one_share':
        value = (sum(ends) / sum(starts) - 1) * 100
    else:
        assert item['regime'] == 'equal_dollars'
        value = sum((b / a - 1) for a, b in zip(starts, ends)) / 3 * 100
    exact = D(value.numerator) / D(value.denominator)
    return quant(exact)

def candidate_value(s):
    match = re.fullmatch(r'The portfolio price return is (-?\d+(?:\.\d+)?)%\.', s)
    assert match
    return quant(match[1])

def symbolic_certificate(expression,item):
    """Conservative source binding and rational-function identity, never eval.

    Repeated source prices make a numeric literal ambiguous; use the canonical
    target rather than guessing its symbolic binding. A failed certificate is
    not asserted to be a semantic error.
    """
    triples=re.findall(r'Stock ([XYZ]) starts at \$(\d+) and ends at \$(\d+)\.',item['question'])
    starts=sp.symbols('s0:3',positive=True);ends=sp.symbols('e0:3',positive=True)
    prices=[D(a) for _,a,_ in triples]+[D(b) for _,_,b in triples]
    structural={D(0),D(1),D(3),D(100)}
    if len(set(prices))!=6 or set(prices)&structural:
        return dict(certified=False,reason='Ambiguous repeated price or price/structural-constant collision; canonicalize without labeling the expression wrong')
    binding=dict(zip(prices,[*starts,*ends]))
    tree=ast.parse(expression,mode='eval');assert sum(1 for _ in ast.walk(tree))<=120
    def convert(n,depth=0):
        assert depth<=20
        if isinstance(n,ast.Expression):return convert(n.body,depth+1)
        if isinstance(n,ast.Constant) and type(n.value) in [int,float]:
            value=D(str(n.value))
            if value in binding:return binding[value]
            if value in structural:return sp.Rational(str(value))
            raise ValueError('Literal is not a uniquely bound source price or approved structural constant')
        if isinstance(n,ast.UnaryOp) and isinstance(n.op,(ast.USub,ast.UAdd)):
            return (-1 if isinstance(n.op,ast.USub) else 1)*convert(n.operand,depth+1)
        if isinstance(n,ast.BinOp):
            a,b=convert(n.left,depth+1),convert(n.right,depth+1)
            if isinstance(n.op,ast.Add):return a+b
            if isinstance(n.op,ast.Sub):return a-b
            if isinstance(n.op,ast.Mult):return a*b
            if isinstance(n.op,ast.Div):
                if b.is_zero is not False:raise ValueError('Denominator is not certified nonzero over positive source prices')
                return a/b
        raise ValueError('Unsupported expression structure')
    target=(sum(ends)/sum(starts)-1)*100 if item['regime']=='one_share' else sum((b/a-1) for a,b in zip(starts,ends))*100/3
    try:
        equivalent=sp.cancel(convert(tree)-target)==0
    except (ValueError,AssertionError,ZeroDivisionError):
        return dict(certified=False,reason='No approved unambiguous source-only symbolic expression; use canonical target')
    return dict(certified=bool(equivalent),reason='Rational-function identity under unique source-price bindings' if equivalent else 'Expression does not have the target rational-function identity under the stated bindings')

data = []
for r in rows:
    x = items[r['item_key']]
    original = json.loads(calls[r['call_hash']]['response']['outputs'][0]['text'])
    target = x['verified_target']
    truth = independent_target(x)
    assert rounded(target['calculation']) == quant(target['return_percent']) == truth
    assert target['allocation'] == x['regime']
    av, bv = candidate_value(x['a']), candidate_value(x['b'])
    assert av != bv
    assert (av if target['final_decision'] == 'A' else bv) == truth
    program = rounded(original['calculation'])
    own_number = quant(original['return_percent'])
    chosen = av if original['final_decision'] == 'A' else bv
    # These observations require no current correctness label or true regime.
    feedback = dict(executed_percentage=str(program),
                    program_matches_reported_number=program == own_number,
                    chosen_candidate_matches_program=program == chosen,
                    unique_candidate_matching_program='A' if program == av else 'B' if program == bv else None,
                    limitation='Internal arithmetic consistency does not establish that the chosen allocation formula is appropriate.')
    labels = dict(program_numeric_outcome_correct=program == truth,
                  allocation_correct=original['allocation'] == x['regime'],
                  stated_number_correct=own_number == truth,
                  final_choice_correct=chosen == truth)
    # A matching point value alone is not enough: copying a candidate constant
    # could also match. Preserve only a source-bound symbolic identity.
    certificate=symbolic_certificate(original['calculation'],x)
    repaired = dict(target)
    if certificate['certified']:
        assert labels['program_numeric_outcome_correct']
        repaired['calculation'] = original['calculation']
    assert rounded(repaired['calculation']) == truth
    changed = [key for key in repaired if original[key] != repaired[key]]
    full_input = 'QUESTION\n' + x['question'] + '\nRESPONSE A\n' + x['a'] + '\nRESPONSE B\n' + x['b']
    messages = [dict(role='system', content=manifest['system']), dict(role='user', content=full_input),
                dict(role='assistant', content=json.dumps(original)),
                dict(role='user', content='A bounded arithmetic checker reports: ' + json.dumps(feedback) +
                     '\nRecheck the allocation requested by the question, reconcile the fields, and return a corrected JSON object. If already correct, preserve it.')]
    data.append(dict(item_key=x['key'],group=x['group'],model=r['model'],subsplit=x['subsplit'],
                     call_hash=r['call_hash'],original=original,observable_feedback=feedback,
                     component_labels=labels,program_symbolic_certificate=certificate,changed_fields=changed,messages=messages,
                     target=json.dumps(repaired),
                     source_role='Inspected synthetic regression/curriculum material; not a new untouched test',
                     split='development' if int(x['group'].rsplit('-',1)[1]) < 6 else 'diagnostic_validation'))

def summarize(z):
    terminal = [r for r in z if r['component_labels']['final_choice_correct']]
    return dict(n=len(z),source_price_scenarios=len({r['group'] for r in z}),
                terminal_successes=len(terminal),
                terminal_successes_with_wrong_program=sum(not r['component_labels']['program_numeric_outcome_correct'] for r in terminal),
                terminal_successes_with_any_component_error=sum(not all(r['component_labels'].values()) for r in terminal),
                all_components_correct=sum(all(r['component_labels'].values()) for r in z),
                source_bound_symbolically_certified_programs=sum(r['program_symbolic_certificate']['certified'] for r in z),
                numerically_correct_but_not_symbolically_certified=sum(r['component_labels']['program_numeric_outcome_correct'] and not r['program_symbolic_certificate']['certified'] for r in z),
                program_correct_but_final_wrong=sum(r['component_labels']['program_numeric_outcome_correct'] and not r['component_labels']['final_choice_correct'] for r in z),
                changed_field_counts=dict(collections.Counter(k for r in z for k in r['changed_fields'])))

stats = []
for model in sorted({r['model'] for r in data}):
    for wording in ['original_wording', 'fresh_wording']:
        z=[r for r in data if r['model']==model and r['subsplit']==wording]
        stats.append(dict(model=model,subsplit=wording,**summarize(z)))
dev = {r['group'] for r in data if r['split']=='development'}
val = {r['group'] for r in data if r['split']=='diagnostic_validation'}
assert len(dev)==6 and len(val)==2 and not dev & val
assert len({(r['call_hash'],r['item_key']) for r in data})==192
path=O/'verified_corrections.jsonl'
path.write_text(''.join(json.dumps(r)+'\n' for r in data))
result=dict(status='Offline corpus-building proof of concept; no new model calls, no training, no new performance claim',
            new_api_calls=0,new_api_cost=0,overall=summarize(data),by_condition=stats,
            unique_presentations=len(items),price_scenarios=8,concept_families=1,
            development_groups=sorted(dev),diagnostic_validation_groups=sorted(val),
            source_cache_sha256=hashlib.sha256((H/'procedure_control/predictions.jsonl').read_bytes()).hexdigest(),
            corpus_sha256=hashlib.sha256(path.read_bytes()).hexdigest(),
            limitations=['Numeric outcome equality is not proof of globally correct symbolic semantics',
                         'Targets preserve original programs only with unique source-literal bindings and a SymPy rational-function identity; uncertified programs are canonicalized, not all labeled wrong',
                         'Checker feedback sees execution and self-consistency, not true allocation or evaluation labels',
                         'Targets use explicitly specified synthetic allocation and independently computed Fraction arithmetic',
                         'All source groups were previously inspected; the split is for future development convenience, not untouched confirmation',
                         'Rollouts come from three fixed models; no student-update/resampling loop or token-distribution matching was run'])
(O/'metrics.json').write_text(json.dumps(result,indent=2)+'\n')
print(json.dumps(result,indent=2))
