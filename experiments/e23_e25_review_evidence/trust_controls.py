"""Post-hoc controls for prior knowledge and acting on disagreements with the supplied reference."""
import csv,gzip,json
import numpy as np
from pairs import HERE,load
from score_new import boot
def main():
    all_rows=list(csv.DictReader(gzip.open(HERE/'human-decisions.csv.gz','rt')));out={};by_model={}
    for m in ['qwen','llama']:
        rr={r['id']:r for r in all_rows if r['judge']==m}
        valid_rows=list(csv.DictReader(gzip.open(HERE/(m+'-stress-decisions.csv.gz'),'rt')))
        def col(k):return np.array([float(r[k]) for r in valid_rows])
        true,false=col('judge_true'),col('judge_false');mt,mf=col('mech_true'),col('mech_false')
        blind=col('blind')
        init=np.array([float(rr[r['id']]['initial']) for r in valid_rows])
        agree=np.array([not int(rr[r['id']]['split']) and not int(rr[r['id']]['missing']) for r in valid_rows])
        without=np.array([float(rr[r['id']]['active_output']) for r in valid_rows])
        result={'prior_only_discrimination':boot(2*blind-1),'reference_changes_hidden_accuracy':boot(true-false),'mixtures':{}}
        # The paired stress subset has one hidden-correct candidate that always matches the trustworthy probe.
        assert (mt==1).all() and (mf==0).all()
        by_model[m]=true+false-1
        for rate in [0,.01,.05,.10,.25,.50,1]:
            judge=(1-rate)*true+rate*false;rule=(1-rate)*mt+rate*mf
            gated_truth=np.where(agree,init,mt);gated_false=np.where(agree,init,mf)
            guard=(1-rate)*gated_truth+rate*gated_false
            # Count each observed reference and its counterfactual with its probability weight.
            # Allocate a quarter in expectation; randomize ties in a priority group.
            def priority(label):
                target=mt if label==0 else mf
                return np.where(agree & (init!=target),2,np.where(agree,0,1))
            pri=np.stack([priority(0),priority(1)])
            weights=np.broadcast_to(np.array([[1-rate],[rate]]),pri.shape)
            gain=np.stack([true-mt,false-mf])
            use=np.zeros(pri.shape,dtype=float);left=len(init)*.25
            for k in (2,1,0):
                total=weights[pri==k].sum()
                if total>0:
                    fraction=min(left,total)/total;use[pri==k]=fraction;left-=fraction*total
            assert abs(np.sum(use*weights)-len(init)*.25)<1e-8
            selected=rule+(use*weights*gain).sum(0);random=rule+.25*(weights*gain).sum(0)
            controls={'mechanical':rule,'blind':blind,'output_without_ref':without,'agreement_guard':guard}
            result['mixtures'][str(rate)]=dict(judge=float(judge.mean()),controls={k:float(v.mean()) for k,v in controls.items()},
                over={k:boot(judge-v) for k,v in controls.items()},targeted_review=float(selected.mean()),random_review=float(random.mean()),targeted_minus_random=boot(selected-random))
        out[m]=result
    out['paired_discrimination_qwen_minus_llama']=boot(by_model['qwen']-by_model['llama'])
    (HERE/'trust-controls.json').write_text(json.dumps(out,indent=2))
if __name__=='__main__':main()
