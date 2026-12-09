"""Independent raw-to-endpoint replay, parser sensitivity, call and token accounting."""
import gzip,hashlib,json,re,sys
from pathlib import Path
import numpy as np
from pairs import HERE,load,present,digest
sys.path.insert(0,str(HERE.parent/'e21_review_allocation'))
from analyze import boot
def votes(raw,hashes,seed,strict):
    scores=[]
    for i,h in enumerate(hashes):
        txt=raw[h,seed]['text']
        if strict:
            lines=txt.strip().splitlines()
            if not lines:continue
            match=re.fullmatch(r'VERDICT:\s*([AB])',lines[-1].strip().replace('**',''),re.I);hits=[match.group(1).upper()] if match else []
        else:hits=re.findall(r'VERDICT:\s*\**\s*([AB])\b',txt.upper())
        if hits:scores.append(int((hits[-1]=='A')!=bool(i)))
    return scores
def mean_vote(v):
    margin=2*sum(v)-len(v)
    return .5 if margin==0 else float(margin>0)
def main(bench):
    pairs=load(bench+'-pairs.json.gz');prompts=load(bench+'-prompts.json.gz')
    original={r['id']:r for r in load(bench+'-source-inputs.json.gz')}
    traces={r['id']:r for r in load(bench+'-traces.json.gz')};prior=json.loads((HERE/(bench+'-results.json')).read_text())
    for p in pairs:
        t=original[p['id']];r=traces[p['id']];n=len(t['probes'])
        assert n==8 and len(set(map(str,t['probes']+t['hidden'])))==n+len(t['hidden'])
        actual=[[x[0]==y[0] for x,y in zip(r['runs'][m],r['oracle'])] for m in p['generators']]
        assert [sum(a[n:]) for a in actual]==p['hidden_correct']
        assert p['match']==list(map(list,zip(actual[0][:n],actual[1][:n])))
        assert max(p['hidden_correct'])==p['n_hidden'] and int(p['hidden_correct'][0]>p['hidden_correct'][1])==p['gold']
        ids=[j for j in range(n) if r['runs'][p['generators'][0]][j][0]!=r['runs'][p['generators'][1]][j][0]]
        assert p['active']==(ids[0] if ids else 0)
        for cond,hs in p['hashes'].items():
            for i,h in enumerate(hs):
                msg=prompts[h];assert digest(msg)==h
                cs=[present(t['candidates'][m]) for m in (p['generators'][::-1] if i else p['generators'])]
                assert '[PROGRAM A]\n'+cs[0]+'\n\n[PROGRAM B]\n'+cs[1] in msg
                if cond.endswith('_ref'):
                    j=p['active'] if cond.startswith('active') else 0
                    for let,ok in zip('AB',p['match'][j][::-1] if i else p['match'][j]):
                        assert 'Program '+let+' matches the reference on this input: '+('yes' if ok else 'no') in msg
    out={};seed=2402 if bench=='mbpp' else 2502
    contrasts=[('random_ref','blind'),('random_ref','random_mech'),('active_mech','random_mech'),('active_ref','active_mech'),('active_output','blind')]
    for m in ('qwen','llama'):
        lines=[json.loads(l) for l in (HERE/(bench+'-'+m+'.jsonl')).open()]
        raw={(r['h'],r['seed']):r for r in lines};assert len(raw)==len(lines)
        valid_by={};allvals={};token_tot={}
        for strict in (False,True):
            allvals[strict]={k:[] for k in ['random_ref','active_ref','active_output','blind','active_mech','random_mech']}
            for p in pairs:
                full=True
                for cond in ['blind','random_ref','active_ref','active_output']:
                    v=votes(raw,p['hashes'][cond],seed,strict);winner=mean_vote(v)
                    credit=winner if p['gold'] else 1-winner
                    allvals[strict][cond].append(credit);full=full and len(v)==2
                    if not strict:
                        data=[raw[h,seed] for h in p['hashes'][cond]]
                        token_tot.setdefault(cond,[]).append(sum(r['n_in']+r['n_out'] for r in data))
                valid_by.setdefault(strict,[]).append(full)
                for mode,j in [('active',p['active']),('random',0)]:
                    a,b=p['match'][j]
                    ease=(int(a)==p['gold']) if a!=b else allvals[strict]['blind'][-1]
                    allvals[strict][mode+'_mech'].append(float(ease))
        result={}
        for name,strict,complete in [('original',False,False),('strict_last_line',True,False),('all_four_conditions_readable',False,True)]:
            take=np.array(valid_by[strict]) if complete else np.ones(len(pairs),dtype=bool)
            result[name]={'n':int(take.sum()),'effects':{a+'-'+b:boot((np.array(allvals[strict][a])-allvals[strict][b])[take]) for a,b in contrasts}}
        for k,e in result['original']['effects'].items():assert abs(e['mean']-prior[m]['contrasts'][k]['mean'])<1e-12
        result['mean_total_tokens_per_two_order_review']={k:float(np.mean(v)) for k,v in token_tot.items()}
        result['raw_n']=len(lines);result['raw_sha256']=hashlib.sha256((HERE/(bench+'-'+m+'.jsonl')).read_bytes()).hexdigest()
        out[m]=result
    (HERE/(bench+'-audit.json')).write_text(json.dumps(out,indent=2))
    print('Verified labels, display order, matched budget conditions and main endpoints on',len(pairs),'functions.')
if __name__=='__main__':main(sys.argv[1])
