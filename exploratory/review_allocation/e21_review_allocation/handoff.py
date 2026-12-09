"""Can disagreement identify where a different judge adds value to a fresh decision?"""
import itertools
import json
import pandas as pd
from analyze import HERE, SEEDS, boot, load_model, read, score_votes, selected
from policy import canonical, key, parse, state


def run():
    pairs = read('pairs.json.gz')
    starter = load_model('llama', pairs)
    reviewer = load_model('qwen', pairs)
    rows = []
    for item in pairs:
        def draws(raw):
            return [[parse(raw[h, seed]['text']) for h in item['hashes'][2:]] for seed in SEEDS]
        original, other = draws(starter), draws(reviewer)
        for signal, baseline, review in itertools.permutations(range(3)):
            initial = canonical(original[baseline])
            extra = canonical(other[review])
            rows.append(dict(id=item['id'], bench=item['bench'], tie=key(item['id']), state=state(original[signal]),
                roles=f'{signal}-{baseline}-{review}', base=score_votes(initial,item['gold']),
                cross=score_votes(initial+extra,item['gold']), handoff=score_votes(extra,item['gold'])))
    out = {}
    for bench, records in pd.DataFrame(rows).groupby('bench'):
        contrasts = []
        for _, draw in records.groupby('roles'):
            mask, _ = selected(draw, .25)
            handoff_gain = draw.handoff - draw.base
            contrasts.append(pd.DataFrame(dict(id=draw.id, cross_vs_random=(mask-mask.mean())*(draw.cross-draw.base),
                handoff_vs_random=(mask-mask.mean())*handoff_gain,
                handoff_vs_all_qwen=draw.base+mask*handoff_gain-draw.handoff)))
        per_question = pd.concat(contrasts).groupby('id').mean()
        out[bench] = {col:boot(per_question[col]) for col in per_question}
    (HERE/'handoff.json').write_text(json.dumps(out,indent=2))

if __name__=='__main__':
    run()
