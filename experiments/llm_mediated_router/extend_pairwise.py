"""Authorized JudgeBench and MT-Bench human extension; original run stays immutable."""
import argparse,asyncio,json
from pathlib import Path
import run as runtime
OUT=runtime.HERE/'results/pairwise_extension_v1'
runtime.PATHS={b:f'experiments/cross_benchmark/results/{b}/judgments.jsonl' for b in ['judgebench','mtbhuman']}
runtime.COUNTS={b:[0,2,4] for b in runtime.PATHS}
original_load=runtime.load_data

def load_data(bench):
 data=original_load(bench)
 if bench=='mtbhuman':
  import pyarrow as pa
  path=next((Path.home()/'.cache/huggingface/datasets/lmsys___mt_bench_human_judgments').rglob('*-human.arrow'))
  records=pa.ipc.open_stream(pa.memory_map(str(path),'r')).read_all().to_pylist();conversations={}
  for r in records:
   ma,mb=r['model_a'],r['model_b'];a,b=sorted([ma,mb]);ca,cb=(r['conversation_a'],r['conversation_b']) if ma==a else (r['conversation_b'],r['conversation_a']);turn=r['turn'];pid=f"mtbh-{r['question_id']}-{a}-{b}-t{turn}";conversations[pid]=(ca[:2*turn],cb[:2*turn])
  for x in data:
   a,b=conversations[x['pair_id']]
   if x['order']:a,b=b,a
   assert a[-1]['content']==x['a'] and b[-1]['content']==x['b']
   render=lambda c:'\n\n'.join('['+m['role'].upper()+']\n'+m['content'] for m in c)
   x['a'],x['b']=render(a),render(b)
   x['question']='Compare the FINAL assistant responses to the final user request, using each complete conversation below as context. Respect helpfulness, accuracy and instruction following.'
 return data
runtime.load_data=load_data
if __name__=='__main__':
 p=argparse.ArgumentParser();p.add_argument('action',choices=['prepare','run']);p.add_argument('--preflight-only',action='store_true');p.add_argument('--budget',type=float,default=6.5);p.add_argument('--concurrency',type=int,default=16);p.add_argument('--limit',type=int);a=p.parse_args();a.out=str(OUT)
 if a.action=='prepare':runtime.prepare(OUT)
 else:asyncio.run(runtime.run(a))
