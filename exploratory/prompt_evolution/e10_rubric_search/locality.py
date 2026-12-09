"""Post-freeze E11 diagnostic. Human ratings used only for retrospective subgroup analysis."""
import asyncio
import fcntl
import time
import numpy as np
from memory import DEST,REV,SentenceTransformer,torch,worst
from run import OUT,DEADLINE,ASPECT,Path,Engine,load,save
async def main():
    status=load(DEST/'completion.json');m=load(OUT/'manifest.json');ledger=Engine(OUT,budget=19.90);await ledger.init()
    torch.set_num_threads(2)
    model=SentenceTransformer(str(Path.home()/'.cache/huggingface/hub/models--sentence-transformers--all-MiniLM-L6-v2/snapshots'/REV),device='cpu',local_files_only=True)
    for slug in status['admitted']:
        if ledger.spent>19.75 or time.time()>DEADLINE-180:break
        n=slug.split('-')[0];p=DEST/slug;disc=load(p/'discovery.json');freeze=load(p/'freeze.json');test=load(p/'test.json');ids=freeze['test_ids']
        if not disc['semantic']:continue
        v=model.encode([a['diagnosis'] for a in disc['incidents']],normalize_embeddings=True,show_progress_bar=False)
        labels=np.array(disc['cluster']['labels']);groups=sorted(set(labels));centers=np.array([v[labels==g].mean(0) for g in groups]);centers/=np.linalg.norm(centers,axis=1)[:,None]
        initial=test[''];out=[]
        for k,doc in enumerate(ids):
            rs=m['data'][n][doc];pred=initial['pred'][4*k:4*k+4]
            if any(4*k<=z<4*k+4 for z in initial['invalid']):continue
            w=worst(rs,pred)
            if not w:continue
            gap,_,i,j=w
            evidence=(f"Article: {rs[i]['article']}\nHuman-preferred summary: {rs[i]['summary']}\nHuman score {rs[i]['gold']:.2f}; neutral judge {pred[i]}."
                      +f"\nLower-rated summary: {rs[j]['summary']}\nHuman score {rs[j]['gold']:.2f}; neutral judge {pred[j]}.")
            prompt=f'Describe ONE plausible criterion-level distinction in {ASPECT[n]} accounting for this ranking disagreement in at most 25 words. Abstract away the topic, names and numbers. Give the specific contrast between the summaries. No advice or preamble.\n'+evidence
            out.append(dict(doc=doc,offset=4*k,i=i,j=j,gap=gap,prompt=prompt))
        async def diagnosis(x):
            rec=await ledger.call('9b',[dict(role='user',content=x['prompt'])],dict(phase='memory-locality'),max_tokens=96)
            return rec['response']['outputs'][0]['text'].strip()
        diags=await asyncio.gather(*(diagnosis(x) for x in out))
        for x,dg in zip(out,diags):
            x.pop('prompt');x['diagnosis']=dg
            if not dg:continue
            similarities=centers@model.encode([dg],normalize_embeddings=True,show_progress_bar=False)[0]
            x['cluster']=int(groups[similarities.argmax()]);x['cosine']=float(np.max(similarities))
            x['exposure_round']=next((i for i,r in enumerate(disc['semantic'],1) if r['cluster']==x['cluster']),None)
            a=x['offset']+x['i'];b=x['offset']+x['j'];x['correct']={name:[test[r]['pred'][a]>test[r]['pred'][b] and a not in test[r]['invalid'] and b not in test[r]['invalid'] for r in path] for name,path in freeze['paths'].items()}
        save(p/'locality.json',out)
    save(DEST/'final_ledger.json',dict(calls=ledger.calls,spent=ledger.spent,finished=time.time()))
if __name__=='__main__':
    with (OUT/'lock').open('a') as lock:
        fcntl.flock(lock,fcntl.LOCK_EX|fcntl.LOCK_NB)
        asyncio.run(asyncio.wait_for(main(),max(1,DEADLINE-time.time())))
