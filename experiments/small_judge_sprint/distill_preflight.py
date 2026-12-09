"""Tokenize cached supervised examples locally; no training or sampling calls."""
import json,sys
from pathlib import Path
from transformers import AutoTokenizer
from tinker_cookbook import renderers
from tinker_cookbook.supervised.data import conversation_to_datum
HERE=Path(__file__).resolve().parent;OUT=HERE/'distillation'
tokenizer=AutoTokenizer.from_pretrained('Qwen/Qwen3.5-4B',local_files_only=True)
renderer=renderers.get_renderer('qwen3_5_disable_thinking',tokenizer,model_name='Qwen/Qwen3.5-4B')
res={}
for name in ['labels_matched','teacher_rationale','labels_expanded']:
 rows=[json.loads(l) for l in (OUT/(name+'.jsonl')).open()];lengths=[];target_lengths=[]
 for x in rows:
  d=conversation_to_datum(x['messages']+[{'role':'assistant','content':x['target']}],renderer,max_length=None,train_on_what=renderers.TrainOnWhat.LAST_ASSISTANT_MESSAGE,reduction='mean');n=d.model_input.length;assert n<65536;lengths.append(n);target_lengths.append(sum(v>0 for v in d.loss_fn_inputs['weights'].data))
 res[name]={'examples':len(rows),'tokens_per_epoch':sum(lengths),'max_sequence':max(lengths),'assistant_tokens_per_epoch':sum(target_lengths),'cost_per_epoch':sum(lengths)*.737/1e6,'two_epoch_training_estimate':sum(lengths)*2*.737/1e6,'price_basis':'Qwen3.5-4B $0.737/M processed training tokens; full sequence including masked input counted','training_started':False}
(OUT/'token_preflight.json').write_text(json.dumps(res,indent=2));print(json.dumps(res,indent=2))
