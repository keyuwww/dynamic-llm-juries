"""GPU pilot only: original prompts, TRAIN fold0, no search/test selection."""
import asyncio
import json
import sys
import time
from pathlib import Path
import single_answer_search as s
import prepare_rewardbench_fit as prep
sys.path.insert(0,str(s.ROOT/'experiments/judge_confidence'))
from jc_common import modal_env


async def main():
    assert modal_env(),'Modal credentials missing'
    import modal_evolution_gpu as gpu
    out=prep.OUT/'model_strength_modal_v1';out.mkdir(exist_ok=True)
    m=json.loads((prep.OUT/'manifest.json').read_text());allowed=set(m['folds'][0]['parts']['train'])
    selected=[]
    for cat in ('finance','math','code'):
        for label in (0,1):selected.extend([x for x in m['items'] if x['key'] in allowed and x['category']==cat and x['gold']==label][:10])
    requests=[dict(hash=s.digest([x['key'],'original']),item=x['key'],gold=x['gold'],category=x['category'],messages=s.messages(m,s.original(m),x)) for x in selected]
    s.dump(out/'preflight_requests.json',requests)
    # No full evolution is launched by this script. Two batches per model measure
    # warm throughput without confusing one-time model loading with steady state.
    async with gpu.app.run():
        cached=await gpu.cache_weights.remote.aio();s.dump(out/'weights_cache.json',cached)
        async def one(key):
            dest=out/key;dest.mkdir(exist_ok=True);judge=gpu.Judge(model_key=key)
            first_call=await judge.generate.spawn.aio(requests)
            s.dump(dest/'first_call.json',dict(function_call_id=first_call.object_id))
            first=await first_call.get.aio()
            s.dump(dest/'preflight_first.json',first)
            second_call=await judge.generate.spawn.aio(requests)
            s.dump(dest/'warm_call.json',dict(function_call_id=second_call.object_id))
            second=await second_call.get.aio()
            s.dump(dest/'preflight_warm.json',second)
            invalid=sum(not s.parse_verdict(x['text'])['valid'] for x in second['rows'])
            # Loading, CPU and GPU resource lifetimes remain separate from token
            # pricing. This is a throughput projection, not an invoice.
            count=len(second['rows']);rps=count/second['seconds']
            result=dict(complete=True,model=key,n=count,invalid=invalid,warm_requests_per_second=rps,
                        warm_seconds=second['seconds'],load_seconds=second['load_seconds'],
                        gross_train_388032_seconds=388032/rps,
                        gross_train_gpu_usd=388032/rps*.001097,
                        pilot_session_seconds=second['session_seconds'],gpu_usd_per_second=.001097,
                        note='60 original-prompt train-fold0 cases repeated for throughput. Outputs are pilots, not search or held-out results. CPU, storage, idle/load overhead and changed prompts must be added.')
            s.dump(dest/'preflight_summary.json',result);print(json.dumps(result),flush=True)
        await asyncio.gather(*(one(k) for k in gpu.SPECS))


if __name__=='__main__':
    import modal
    with modal.enable_output():asyncio.run(main())
