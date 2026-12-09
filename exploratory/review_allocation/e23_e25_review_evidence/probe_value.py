"""Integrate over all uniformly chosen probes; no inference or reference information in selection."""
import csv,gzip,json,sys
from pairs import HERE,load
from score_new import boot,pick
import numpy as np
def main(bench):
    pairs=load(bench+'-pairs.json.gz');tr={r['id']:r for r in load(bench+'-traces.json.gz')}
    src={r['id']:r for r in load(bench+'-source-inputs.json.gz')}
    decisions=list(csv.DictReader(gzip.open(HERE/(bench+'-decisions.csv.gz'),'rt')));out={};example=None
    for m in ['qwen','llama']:
        df={r['id']:r for r in decisions if r['judge']==m};d=[];cost=[];adv=[];harms=[]
        for p in pairs:
            id=p['id'];r=tr[id];s=df[id];a,b=p['generators'];j=p['active']
            divergent=[u for u in range(8) if r['runs'][a][u][0]!=r['runs'][b][u][0]]
            scores=[pick(x,float(s['blind']),p['gold']) for x in p['match']]
            assert len(divergent)==p['divergences']
            chosen=np.mean([scores[u] for u in divergent]) if divergent else np.mean(scores)
            d.append(chosen-np.mean(scores));cost.append(2*(j+1) if divergent else 16)
            if p['match'][j][0]!=p['match'][j][1]:
                delta=float(s['active_ref'])-float(s['active_mech'])
                adv.append(max(0,delta));harms.append(max(0,-delta))
                if m=='qwen' and example is None and delta<0 and not any(p['exceptions'][j]):
                    t=src[id]
                    if len(json.dumps(t['probes'][j]))+max(len(r['runs'][v][j][1]) for v in [a,b])<160:
                        example=dict(id=id,spec=t['spec'][:300],entry=p['entry'],args=t['probes'][j],canonical=r['oracle'][j][1],
                            outputs=[r['runs'][v][j][1] for v in [a,b]],correct=p['gold'],hidden=p['hidden_correct'],n_hidden=p['n_hidden'],
                            model_credit=float(s['active_ref']),mechanical_credit=float(s['active_mech']))
        out[m]=dict(uniform_divergent_minus_uniform_all=boot(d),sequential_candidate_runs=np.mean(cost),n_resolved=len(adv),
            extra_correct_credit_of_model_on_resolved=sum(adv),extra_lost_credit_of_model_on_resolved=sum(harms))
    out['example']=example
    (HERE/(bench+'-probe-policy.json')).write_text(json.dumps(out,indent=2))
if __name__=='__main__':main(sys.argv[1])
