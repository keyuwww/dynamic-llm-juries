"""Replay weakest-cluster selection on frozen 9B Python judgements with no inference calls.

Uses the locally cached MiniLM encoder. Run with the experiment Python environment.
"""
from pathlib import Path
import json,csv
import numpy as np
from sklearn.cluster import KMeans
from sentence_transformers import SentenceTransformer
import torch
torch.set_num_threads(2)
p=Path(__file__).resolve().parents[1]/Path('experiments/judge_evolution_published/results/train_fit_rewardbench_v2')
items={x['key']:x for x in json.load(open(p/'manifest.json'))['items'] if x['category']=='code'}
rr=list(csv.DictReader(open(p/'analysis_first_parser_repair_v1/predictions.csv')))
base={r['item']:r for r in rr if r['condition']=='baseline/qwen3.5-9b' and r['item'] in items}
ed={r['item']:r for r in rr if r['condition']=='guided_batch_4x3' and r['item'] in items}
qids=sorted({x['qid'] for x in items.values()})
qs=[[k for k,x in items.items() if x['qid']==q] for q in qids]
assert len(qs)==164 and all(len(pair)==2 for pair in qs)
def rates(rs):
 return np.array([sum(rs[k]['new_correct']=='True' for k in pair)/2 for pair in qs])
y=rates(base); z=rates(ed)
fold=np.array([int(base[pair[0]]['fold']) for pair in qs]);assert all(len({base[k]['fold'] for k in pair})==1 for pair in qs)
groups=np.array([items[pair[0]]['component'] for pair in qs])
model=SentenceTransformer(str(next((Path.home()/'.cache/huggingface/hub/models--sentence-transformers--all-MiniLM-L6-v2/snapshots').iterdir())),device='cpu',local_files_only=True)
x=model.encode([items[pair[0]]['conv'][0]['content'] for pair in qs],normalize_embeddings=True,show_progress_bar=False)
target=np.zeros(len(y),bool)
for f in range(5):
 train=fold!=f; test=~train;assert not set(groups[train])&set(groups[test])
 km=KMeans(n_clusters=4,random_state=42,n_init=20).fit(x[train]);rank=[y[train][km.labels_==j].mean() for j in range(4)]
 sub=km.predict(x[test])==np.argmin(rank);target[test]=sub
 print(f,int(sub.sum()),y[test][sub].mean(),y[test][~sub].mean())
for n,mask in [('target',target),('others',~target)]:
 print(n,mask.sum(),int(np.round(2*(1-y[mask]).sum())),y[mask].mean(),z[mask].mean())
