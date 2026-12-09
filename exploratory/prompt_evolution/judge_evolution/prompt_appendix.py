"""Render verbatim saved prompts; never reconstruct from mutable runner source."""
import json
from html import escape as esc

def render_prompt_appendix(out, candidates, evaluations):
    requests = {r['hash']: r for r in map(json.loads, (out/'requests.jsonl').open())}
    export = {'description': 'Verbatim message payloads from completed active evaluations; one search-item example per candidate and all four active mutation calls.', 'judges': [], 'optimizers': []}
    parts = ['<h2>Exact prompts used in the run</h2><details id="exact-prompts"><summary>Expand exact judge and optimizer prompts</summary><p>These messages are copied verbatim from saved requests, including the shared rules, benchmark objective, output contract, and actual example inputs. Each candidate shows one real <b>search-set</b> item; workflow examples include the actual first-call evidence passed to the final call. Item text varies across requests. All models use these same instruction strings; their renderers and token limits differ as documented above.</p><p><b>Optimizer examples contain development labels.</b> Those labels were not supplied to the judge on its current item. This appendix covers every seed and active evolved candidate, plus all four active mutation requests; abandoned setup requests remain in the raw archive.</p><p><a href="../experiments/judge_evolution/results/baseline_v3/exact_prompt_examples.json">Download these exact messages as JSON</a>. The complete request archive is <code>requests.jsonl</code>.</p>']
    def payload(record):
        cfg = record['config']
        result = [f'<p><code>{esc(record["hash"])}</code> · {esc(cfg["model"])} · renderer {esc(cfg["renderer"])} · max output {cfg["max_tokens"]} · temperature {cfg["temperature"]} · seed {cfg["seed"]}</p>']
        for msg in cfg['messages']:
            result.append(f'<p><b>{esc(msg["role"].upper())} — exact message</b></p><pre>{esc(msg["content"])}</pre>')
        return ''.join(result)
    seen_optimizers = set()
    for bench, pool in candidates.items():
        parts.append(f'<details><summary>{"BFF pairwise" if bench=="bffpair" else "AlpacaFarm"} — all eight candidates</summary>')
        for cid, candidate in pool.items():
            example = next(r for r in evaluations if r['bench']==bench and r['phase']=='search' and r['candidate']==cid and r['model']=='qwen3.5-9b')
            parts.append(f'<details><summary>{esc(cid)} · {esc(candidate["family"])} · generation {candidate["generation"]}</summary><p>Example item: <code>{esc(example["item_key"])}</code>. Evidence access: <code>{esc(candidate["flow"])}</code>.</p>')
            samples = []
            for i, key in enumerate(example['call_hashes']):
                req = requests[key]
                stage = 'Final judgment' if i==len(example['call_hashes'])-1 else 'Evidence generation'
                parts.append(f'<details><summary>Call {i+1}: {stage} — full system and user messages</summary>'+payload(req)+'</details>')
                samples.append({'stage':stage, 'request_hash':key, 'config':req['config']})
            export['judges'].append({'bench':bench,'candidate':cid,'item_key':example['item_key'],'calls':samples})
            parts.append('</details>')
            optimizer = candidate.get('optimizer_hash')
            if optimizer and optimizer not in seen_optimizers:
                seen_optimizers.add(optimizer)
                export['optimizers'].append({'bench':bench,'generation':candidate['generation'],'request_hash':optimizer,'config':requests[optimizer]['config']})
        parts.append('</details>')
    parts.append('<details><summary>120B optimizer — exact mutation prompts and labeled feedback</summary>')
    for opt in export['optimizers']:
        parts.append(f'<details><summary>{esc(opt["bench"])} · mutation round {opt["generation"]}</summary>'+payload(requests[opt['request_hash']])+'</details>')
    parts.append('</details></details>')
    (out/'exact_prompt_examples.json').write_text(json.dumps(export,ensure_ascii=False,indent=2))
    assert len(export['judges'])==16 and len(export['optimizers'])==4
    return '\n'.join(parts)
