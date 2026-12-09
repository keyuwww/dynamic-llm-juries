"""Replay measured token counts for each frozen inference procedure, excluding search."""
from hashlib import sha256
import json,sqlite3,zlib
from report import D,HERE,load,table,REPORT
from ties import prepare,PAIRS,e
from run import ASPECT,REF,sample

def main():
    lookup={}
    for dbfile in (HERE.parent/'e10_rubric_search/results/cache.sqlite',D/'cache.sqlite'):
        db=sqlite3.connect('file:'+str(dbfile)+'?mode=ro',uri=True)
        for req,out in db.execute('select r.payload,c.payload from requests r join calls c on r.hash=c.hash'):
            config=json.loads(zlib.decompress(req))['config']
            if config['model']!='Qwen/Qwen3.5-9B' or config['temperature']!=0 or config['max_tokens'] not in (16,32):continue
            text=config['messages'][0]['content'];rec=json.loads(zlib.decompress(out));raw=rec['response']
            lookup[(sha256(text.encode()).digest(),config['max_tokens'])]=(raw['n_in']*.30+raw['n_out']*.807)/1e6
    def cost(prompt,cap):return lookup[sha256(prompt.encode()).digest(),cap]
    expert=load(D/'expert/analysis.json')
    results={};rows=[]
    for task in ('tc','pc','newsroom','summeval','webnlg'):
        root=D/('external' if task=='webnlg' else 'ties');loc=root/task
        if not (loc/'complete.json').exists():continue
        if task=='webnlg':
            m=load(root/'manifest.json');docs=m['data'];base=load(root/'baseline.json')['scores'];plans=m['plans']
        else:docs,base,plans=prepare(task)
        originals=(load(D/'manifest.json')['data'][task] if task in ('tc','pc') else load(HERE.parent/'e10_rubric_search/results/manifest.json')['data'][task] if task!='webnlg' else {})
        asp={'tc':'overall next-reply quality','pc':'overall next-reply quality','webnlg':'semantic fidelity to the supplied facts','newsroom':'summary relevance','summeval':'summary coherence'}[task]
        total=dict(original=0.,fixed=0.,evolved=0.,full=0.)
        for slug,sp in plans.items():
            fr=load(loc/(slug+'-freeze.json'));learned=fr['lineage'][fr['selected']]
            for d in sp['test']:
                row=docs[d]
                for i,text in enumerate(row['texts']):
                    if task in ('tc','pc'):p=e.prompt(originals[d],text,'')
                    elif task=='webnlg':p='Rate the semantic fidelity of the text to the supplied facts on a scale from 1 (very poor) to 5 (excellent).\n'+row['source']+'\nText:\n'+text+'\nReturn one integer from 1 to 5.'
                    else:
                        p=(REF/'judge.txt').read_text().replace('[Aspect]',ASPECT[task]).replace('[Calibrated criteria for evaluating this aspect]','').replace('[Article and Summary to be evaluated]',sample(originals[d][i]))
                    val=cost(p,32);total['original']+=val;total['evolved']+=val;total['fixed']+=val
                for i,j in PAIRS:
                    for x,y in ((i,j),(j,i)):
                        def msg(rule):
                            return (f'Compare these two candidates solely on {asp} using the supplied context. Which is better?\nAdditional guidance:\n'
                                    +rule+'\n'+row['source']+'\nCandidate A:\n'+row['texts'][x]+'\nCandidate B:\n'+row['texts'][y]+'\nReturn only A or B.')
                        standard=cost(msg(''),16);total['full']+=standard
                        if base[d][i]==base[d][j]:total['fixed']+=standard;total['evolved']+=cost(msg(learned),16)
        if task in expert:total['expert']=expert[task]['state']['cost']
        results[task]=dict(contexts=len(docs),cost=total)
        rows.append([task,len(docs)]+[f"${total[x]:.3f}" if x in total else '—' for x in ('original','fixed','evolved','full','expert')])
    (D/'serving-cost.json').write_text(json.dumps(results,indent=2))
    h='<h3>Cost to judge exactly the same held-out items</h3><p>Estimated from measured input and output tokens. Each row covers four outputs per source. Search and data preparation are excluded. The 120B cost includes any formatting retries. Historical rate cards and model settings are those configured in this project.</p>'+table(['Corpus','Sources','9B original','9B fixed tie-break','9B evolved tie-break','9B full pairwise','120B direct'],rows)
    text=REPORT.read_text();REPORT.write_text(text.replace('<details><summary>120B formatting',h+'<details><summary>120B formatting'))
if __name__=='__main__':main()
