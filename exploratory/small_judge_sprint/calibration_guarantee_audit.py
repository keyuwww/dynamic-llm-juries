"""Cost-free exact counterexample + Monte Carlo for the published SCOPE risk definition.
No judge data, no locked test, no API calls. Tied scores are one indivisible threshold block.
"""
import json,math
from pathlib import Path
import numpy as np
H=Path(__file__).parent;O=H/'calibration';O.mkdir(exist_ok=True)
alpha=.1;p=.2;n=10;repeats=2000000;rng=np.random.default_rng(20261109)
# With one tied score all examples are accepted or all abstained.
# Feasibility: sum(error-alpha) <= -1. For n=10, alpha=.1, only zero errors qualifies.
errors=rng.binomial(n,p,repeats);accept=errors-alpha*n<=-1+1e-12;test_error=rng.binomial(1,p,repeats)
prob_accept=(1-p)**n
analytic=dict(alpha=alpha,true_error=p,n_calibration=n,score='constant',calibration_acceptance_event='all ten calibration predictions correct',probability_of_acceptance=prob_accept,joint_error_and_acceptance=prob_accept*p,ratio_of_expectations=p,expected_test_linearized_loss=prob_accept*(p-alpha),expected_joint_average_loss=prob_accept*(-n*alpha+(p-alpha))/(n+1))
mc=dict(repeats=repeats,seed=20261109,acceptance_frequency=float(accept.mean()),accepted_count=int(accept.sum()),joint_error_and_acceptance=float((accept*test_error).mean()),ratio_of_expectations=float(test_error[accept].mean()),monte_carlo_se=float(math.sqrt(p*(1-p)/accept.sum())))
assert analytic['ratio_of_expectations']>alpha
assert abs(mc['ratio_of_expectations']-p)<5*mc['monte_carlo_se']
# Additional non-tied uninformative-score simulation: sort scores, scan cumulative loss, largest feasible threshold.
checks=[]
for size in [10,50,100]:
 trials=50000;conf=rng.random((trials,size));err=rng.binomial(1,p,(trials,size));order=np.argsort(conf,axis=1);ordered=np.take_along_axis(err,order,axis=1);cum=np.cumsum(ordered-alpha,axis=1);feasible=cum<=-1+1e-10;positions=np.arange(1,size+1);k=np.max(np.where(feasible,positions,0),axis=1);sorted_scores=np.sort(conf,axis=1);threshold=np.where(k>0,sorted_scores[np.arange(trials),np.maximum(k-1,0)],-np.inf);new_score=rng.random(trials);selected=new_score<=threshold;new_error=rng.binomial(1,p,trials);checks.append(dict(n=size,trials=trials,accepted=int(selected.sum()),coverage=float(selected.mean()),accepted_error=float(new_error[selected].mean()) if selected.any() else None))
result=dict(analytic=analytic,monte_carlo=mc,non_tied_simulations=checks,scope='Theorem 2.1 and Appendix A Eq13 as printed in the official ICML 2026 PDF; not a claim about other risk definitions or empirical BPE utility.',source='https://proceedings.mlr.press/v306/badshah26a.html',pdf_sha256='8b3837254076ddd58b6807debea2b71f6082e8e81cdab7fbbeb235e2308dafe3')
(O/'guarantee_audit.json').write_text(json.dumps(result,indent=2));print(json.dumps(result,indent=2))
