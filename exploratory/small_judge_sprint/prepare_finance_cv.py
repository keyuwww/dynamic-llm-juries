"""Three fixed source-group training folds outside the primary reserved test.
No locked outcomes are used for partitioning or algorithm selection. No calls dispatched.
"""
import json,random,sys,hashlib,collections
from pathlib import Path
import pandas as pd
from transformers import AutoTokenizer
from tinker_cookbook import renderers
from tinker_cookbook.supervised.data import conversation_to_datum
H=Path(__file__).parent;sys.path.insert(0,str(H));from playbook import e
O=H/'finance_cv';O.mkdir(exist_ok=True);m=json.loads((H/'manifest.json').read_text());reserved=set(m['sources']['bffpair']['test_groups']);data=[x for x in e.load_data('bffpair') if x['group'] not in reserved];d=pd.read_pickle(H.parents[1]/'experiments/cross_benchmark/data/bffpair_items.pkl').set_index('key');system=json.loads(next((H/'distillation/labels_matched.jsonl').open()))['messages'][0]['content'];groups=sorted({x['group'] for x in data});strata={g:collections.Counter(str(d.loc[x['key'],'category']) for x in data if x['group']==g).most_common(1)[0][0] for g in groups};folds=[[] for _ in range(3)];rng=random.Random(44791)
for cat in sorted(set(strata.values())):
 gs=[g for g in groups if strata[g]==cat];rng.shuffle(gs)
 for g in gs:
  k=min(range(3),key=lambda j:(sum(strata[v]==cat for v in folds[j]),len(folds[j]),j));folds[k].append(g)
parts={};training_files={};rows=[]
for x in data:rows.append(dict(bench='bffpair',item_key=x['key'],group=x['group'],messages=[dict(role='system',content=system),dict(role='user',content=e.itemtext(x))],target=json.dumps({'final_decision':'A' if x['gold'] else 'B','rationale':''})))
for fold,heldout in enumerate(folds):
 variant='cv_finance_fold'+str(fold);train=[x for x in rows if x['group'] not in set(heldout)];p=H/'distillation'/(variant+'.jsonl');p.write_text(''.join(json.dumps(x,ensure_ascii=False)+'\n' for x in train));parts[variant]=[x for x in data if x['group'] in set(heldout)];training_files[variant]=dict(n=len(train),groups=len(groups)-len(heldout),heldout_n=len(parts[variant]),heldout_groups=len(heldout),sha256=hashlib.sha256(p.read_bytes()).hexdigest())
p=H/'distillation/cv_finance_refit.jsonl';p.write_text(''.join(json.dumps(x,ensure_ascii=False)+'\n' for x in rows));training_files['cv_finance_refit']=dict(n=len(rows),groups=len(groups),sha256=hashlib.sha256(p.read_bytes()).hexdigest());tok=AutoTokenizer.from_pretrained('Qwen/Qwen3.5-4B',local_files_only=True);ren=renderers.get_renderer('qwen3_5_disable_thinking',tok,model_name='Qwen/Qwen3.5-4B')
for variant,meta in training_files.items():
 rs=e.readjsonl(H/'distillation'/(variant+'.jsonl'));lengths=[conversation_to_datum(r['messages']+[dict(role='assistant',content=r['target'])],ren,max_length=None,train_on_what=renderers.TrainOnWhat.LAST_ASSISTANT_MESSAGE,reduction='mean').model_input.length for r in rs];meta.update(tokens=sum(lengths),training_cost_one_epoch=sum(lengths)*.737/1e6)
manifest=dict(seed=44791,folds=folds,strata=strata,parts=parts,training_files=training_files,primary_reserved_groups=sorted(reserved),primary_reserved_outcomes_unread=True,algorithm='Finance-only label SFT, 4B rank16 seed42 LR0.0001, assistant-only per-example mean loss, one epoch, no hyperparameter search.',selection='Three source-group folds stratified by existing category; both orders and every response pair remain together.',new_api_calls=0);e.dump(O/'manifest.json',manifest);print(json.dumps(training_files,indent=2));print('CV training estimate',sum(v['training_cost_one_epoch'] for k,v in training_files.items() if k!='cv_finance_refit'));print('Including final refit',sum(v['training_cost_one_epoch'] for v in training_files.values()))
