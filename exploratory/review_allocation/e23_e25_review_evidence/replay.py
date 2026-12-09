"""Replay the exact observed messages selected by a fallible output-choice model."""
import csv
import gzip
import json
import numpy as np
from e25_oracle import HERE, boot, canonical, decision, load, parse


def read_table(name):
    with gzip.open(HERE / name, 'rt') as stream:
        return list(csv.DictReader(stream))


def main():
    tasks = {row['id']: row for row in load('human-pairs.json.gz')}
    keys = load('human-oracle-pairs.json.gz')
    counterfactuals = load('human-stress-pairs.json.gz')
    decisions = read_table('human-decisions.csv.gz')
    output = {}
    for oracle in ['qwen', 'llama']:
        records = [json.loads(line) for line in (HERE / f'human-{oracle}-oracle.jsonl').read_text().splitlines()]
        votes = {row['h']: parse(row['text']) for row in records}
        policies = {}
        for judge in ['qwen', 'llama']:
            scores = {r['id']: r for r in decisions if r['judge'] == judge}
            stress = read_table(f'{judge}-stress-decisions.csv.gz')
            assert {row['id'] for row in stress} == set(counterfactuals)
            outcomes = []
            for row in stress:
                task_id = row['id']
                pair = tasks[task_id]
                side = decision(canonical([votes[h] for h in keys[task_id]]))
                blind = float(row['blind'])
                observed = float(scores[task_id]['active_output'])
                if side == .5:
                    outcomes.append((blind, blind, blind, observed, 1, 0))
                    continue
                # The predicted output selects the corresponding already-rendered message.
                match = pair['match'][pair['active']]
                assert match[0] != match[1]
                correct_ref = side == int(match[0])
                read_credit = float(row['judge_true' if correct_ref else 'judge_false'])
                mechanical = float(side == pair['gold'])
                outcomes.append((read_credit, mechanical, blind, observed, 0, int(not correct_ref)))
            reader, rule, blind, observed, abstain, wrong = np.array(outcomes).T
            policies[judge] = dict(n=len(stress), abstentions=int(abstain.sum()), wrong_references=int(wrong.sum()),
                accuracy={k:float(v.mean()) for k,v in [('reader',reader),('rule',rule),('blind',blind),('outputs_only',observed)]},
                reader_minus={k:boot(reader-v) for k,v in [('rule',rule),('blind',blind),('outputs_only',observed)]})
        output[oracle] = policies
    (HERE / 'fallible-oracle-replay.json').write_text(json.dumps(output, indent=2))


if __name__ == '__main__':
    main()
