"""Same-item single-120B reference for 9B scalar and tie-restricted judges."""
from collections import defaultdict
import json,numpy as np
from report import D,REPORT,load,rho,compare,fmt,effect,table
from ties import prepare,ranked
def main():
    root=D/'expert';status=load(root/'completion.json');out={}
    for state in status['decisions']:
        if not state['admitted']:continue
        k=state['task'];corrected=root/'format-repair'/(k+'.json')
        v=load(corrected if corrected.exists() else root/(k+'.json'));state=v['state']
        where=D/('external' if k=='webnlg' else 'ties')
        if k=='webnlg':
            m=load(where/'manifest.json');docs=m['data'];plans=m['plans'];b=load(where/'baseline.json')['scores']
        else:docs,b,plans=prepare(k)
        vals=defaultdict(list);valid=[];invalid=set(v['invalid_sources'])
        for slug,sp in plans.items():
            t=load(where/k/(slug+'-test.json'));g=defaultdict(list)
            for d in sp['test']:
                y=docs[d]['gold']
                arms=dict(expert=v['scores'][d],original=b[d],fixed=ranked(b[d],t['standard'][d],True),evolved=ranked(b[d],t['selected'][d],True))
                for a,p in arms.items():g[a].append(rho(y,p))
                if d not in invalid:valid.append(g['evolved'][-1]-g['expert'][-1])
            for a,scores in g.items():vals[a].append(scores)
        out[k]=dict(means={k:float(np.concatenate(x).mean()) for k,x in vals.items()},effects={a:compare(vals[a],vals['expert']) for a in ('original','fixed','evolved')},state=state,valid_only_evolved_minus_expert=float(np.mean(valid)) if valid else None)
    (root/'analysis.json').write_text(json.dumps(out,indent=2))
    h='<h2>E15.4 · How does one 120B judge compare?</h2><p>GPT-OSS-120B scores each output once using the original pointwise prompt, with an allowance for reasoning. Qwen3.5-9B uses the same evaluation items. Its tie-break procedure asks extra pairwise questions. This is a comparison of deployed procedures.</p>'
    h+=table(['Corpus','120B pointwise','9B pointwise','9B + fixed tie-break','9B + evolved tie-break','Evolved 9B − 120B [95% interval]','120B estimated cost'],[[k,*[fmt(r['means'][a]) for a in ('expert','original','fixed','evolved')],effect(r['effects']['evolved']),f"${r['state']['cost']:.2f}"] for k,r in out.items()])
    h+='<details><summary>120B formatting, reserve and exclusions</summary>'+table(['Corpus','Admitted','Reply count','Invalid before / after retry','Difference excluding invalid sources'],[[s['task'],s['admitted'],s.get('replies','—'),f"{s.get('invalid','—')} / {s.get('final_invalid','—')}",fmt(out[s['task']]['valid_only_evolved_minus_expert']) if s['admitted'] and out[s['task']]['valid_only_evolved_minus_expert'] is not None else '—'] for entry in status['decisions'] for s in [out[entry['task']]['state'] if entry['admitted'] else entry]])+'</details><p class="small"><a href="../experiments/e12_repair_groups/EXPERT.md">Reference protocol</a></p>'
    text=REPORT.read_text();REPORT.write_text(text.replace('<details><summary>Source splits',h+'<details><summary>Source splits'))
if __name__=='__main__':main()
