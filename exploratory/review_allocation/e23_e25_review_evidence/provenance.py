"""Verify saved plan coverage, record hashes, and check the order-sensitive program."""
import csv
import gzip
import hashlib
import json
from pathlib import Path
from collect import plan
from pairs import HERE, load
from score_new import boot


def inventory():
    manifest = {}
    for suite in ['mbpp', 'human']:
        planned = {'': {(h, s) for h, s, _ in plan(suite)}}
        if suite == 'human':
            for condition in ['oracle', 'stress']:
                prompts = load(f'human-{condition}-prompts.json.gz')
                planned['-' + condition] = {(h, 2502) for h in prompts}
        for model in ['qwen', 'llama']:
            for suffix, expected in planned.items():
                path = HERE / f'{suite}-{model}{suffix}.jsonl'
                data = path.read_bytes()
                rows = [json.loads(line) for line in data.splitlines()]
                actual = {(r['h'],r['seed']) for r in rows}
                assert actual == expected and len(actual) == len(rows), path.name
                manifest[path.name] = dict(calls=len(rows), sha256=hashlib.sha256(data).hexdigest(),
                    revisions=sorted({r['revision'] for r in rows}), input_tokens=sum(r['n_in'] for r in rows),
                    output_tokens=sum(r['n_out'] for r in rows))
    assert sum(v['calls'] for v in manifest.values()) == 4368
    with gzip.open(HERE/'human-decisions.csv.gz','rt') as f:
        rows = list(csv.DictReader(f))
    sensitivity = {}
    for model in ['qwen','llama']:
        remaining = [r for r in rows if r['judge']==model and r['id']!='HumanEval/143']
        assert len(remaining)==125
        delta = boot([float(r['active_mech'])-float(r['random_mech']) for r in remaining])
        with gzip.open(HERE / (model+'-stress-decisions.csv.gz'),'rt') as f:
            stress = [r for r in csv.DictReader(f) if r['id']!='HumanEval/143']
        sensitivity[model] = dict(n=len(remaining), selected_minus_random=delta, n_stress=len(stress),
            follows_true_minus_false=boot([float(r['follows_true'])-float(r['follows_false']) for r in stress]))
    audit = dict(raw=manifest, total_calls=sum(v['calls'] for v in manifest.values()), exclude_order_sensitive_task=sensitivity)
    (HERE/'provenance.json').write_text(json.dumps(audit,indent=2))


if __name__ == '__main__':
    inventory()
