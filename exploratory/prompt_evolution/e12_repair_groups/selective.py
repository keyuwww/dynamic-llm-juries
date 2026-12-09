"""Offline paired test of reverting an edit when it moves the score too far."""
from collections import Counter,defaultdict
import json
import numpy as np
from report import D,HERE,REPORT,load,compare,effect,rho,table,fmt

def panel(gold,a,b):return tuple(np.asarray(x).reshape(-1,4) for x in (gold,a,b))
def policies(a,b):
    return {'whole':[a,b],
            'blend':[(1-w)*a+w*b for w in (0,.25,.5,.75,1)],
            'selective':[np.where(abs(b-a)<=limit,b,a) for limit in range(5)]}
def main():
    m=load(D/'manifest.json')
    source=HERE.parent/'e10_rubric_search'/'results'; old=load(source/'manifest.json')
    panels=defaultdict(list)
    for label,src,tasks in [('E12',m,('tc','pc')),('E13',m,('tc','pc')),('E10',old,('newsroom','summeval'))]:
        if label=='E13' and not (D/'scoped/completion.json').exists():continue
        for task in tasks:
            for fold in range(3):
                slug=f'{task}-{fold}';sp=src['plans'][slug];data=src['data'][task]
                def gold(part):
                    return [r['gold'] for d in sp[part] for r in (data[d] if label=='E10' else data[d]['replies'])]
                if label=='E10':
                    fr=load(source/slug/'freeze.json');guided=load(source/slug/'guided.json')[fr['best']['guided']]
                    t=load(source/slug/'test.json')
                    dev=panel(gold('dev'),fr['neutral_dev']['pred'],guided['pred'])
                    test=panel(gold('test'),t['neutral']['pred'],t['guided']['pred'])
                else:
                    arm=load(D/slug/'freeze.json')['arms']['behavior']
                    if label=='E12':
                        old_dev,new_dev=arm['dev'][1:];p,c=arm['path'][1:];t=load(D/slug/'test.json')
                    else:
                        s=D/'scoped'/slug;fr=load(s/'freeze.json');cell=fr['cells']['regression_local']
                        old_dev,new_dev=arm['dev'][2],cell['dev'];p,c=fr['parent'],cell['rubric'];t=load(s/'test.json')
                    def flat(x,part):return [v for d in sp[part] for v in x['scores'][d]]
                    dev=panel(gold('dev'),flat(old_dev,'dev'),flat(new_dev,'dev'))
                    test=panel(gold('test'),flat(t[p],'test'),flat(t[c],'test'))
                panels[label+' '+task].append((dev,test))
    out={};details=[]
    for key,folds in panels.items():
        vals=defaultdict(list);changed=0;total=0;choices=[];movements=Counter()
        for fold,(dev,test) in enumerate(folds):
            y,a,b=dev;ty,ta,tb=test;dv=policies(a,b);tv=policies(ta,tb);selected={};deploy={}
            assert np.array_equal(dv['selective'][0],a) and np.array_equal(dv['selective'][-1],b)
            for k,ps in dv.items():
                ds=[np.mean([rho(g,v) for g,v in zip(y,p)]) for p in ps]
                j=int(np.argmax(ds)); selected[k]=j;deploy[k]=tv[k][j]
                vals[k].append([rho(g,v) for g,v in zip(ty,deploy[k])])
            # Post-hoc explanation of what the preselected blend changed.
            tieonly=ta+.02*tb
            vals['tieonly'].append([rho(g,v) for g,v in zip(ty,tieonly)])
            for i in range(4):
                for j in range(i):
                    human=np.sign(ty[:,i]-ty[:,j]);before=np.sign(ta[:,i]-ta[:,j]);after=np.sign(deploy['blend'][:,i]-deploy['blend'][:,j])
                    movements.update(tie_correct=int(np.sum((before==0)&(after*human>0))),tie_wrong=int(np.sum((before==0)&(after*human<0))),formerly_right_lost=int(np.sum((before*human>0)&(after*human<=0))),strict_error_fixed=int(np.sum((before*human<0)&(after*human>0))))
            changed+=int(np.sum(deploy['selective']!=deploy['whole']));total+=ta.size
            choices.append(selected)
            details.append([key,fold+1,'parent' if selected['whole']==0 else 'child',selected['blend']/4,selected['selective']])
        out[key]=dict(means={k:float(np.concatenate(v).mean()) for k,v in vals.items()},versus_blend=compare(vals['selective'],vals['blend']),versus_whole=compare(vals['selective'],vals['whole']),choices=choices,changed=changed,total=total,blend_changes=movements,blend_vs_tieonly=compare(vals['blend'],vals['tieonly']))
    (D/'selective.json').write_text(json.dumps(out,indent=2))
    h='<h2>E14 · Should we revert a large score change?</h2><p>Score each reply with the parent and child rubric. Use validation to choose one rubric for all items, to blend their scores, or to revert the child when it changes the score by more than a chosen amount. Both the blend and selective policies get five options. A deployed blend or selective policy can require two judge calls per reply.</p>'
    h+=table(['Rubric pair / task','Whole','Global blend','Selective edit','Selective − blend [95% interval]','Replies changed vs whole'],[[k,*[fmt(r['means'][a]) for a in ('whole','blend','selective')],effect(r['versus_blend']),f"{r['changed']} / {r['total']}"] for k,r in out.items()])
    h+='<details><summary>Selected thresholds by fold</summary>'+table(['Study / task','Fold','Whole','Child weight','Maximum trusted change'],details)+'</details><p class="small">E12 is primary on Topical-Chat. E13 uses the same conversations. E10 uses historical summary outcomes that helped motivate this question. <a href="../experiments/e12_repair_groups/E14_PROTOCOL.md">Frozen policy comparison</a></p>'
    h+='<details><summary>Why might blending work? Post-hoc breakdown</summary><p>Adding a small weight to the second score can break ties in the original rating even when the two scores are similar. This table separates those new orderings from repairs to strict mistakes.</p>'+table(['Study / corpus','Ties resolved correctly / incorrectly','Strict errors corrected','Previously correct orders lost','Blend − using child only on ties'],[[k,f"{r['blend_changes']['tie_correct']} / {r['blend_changes']['tie_wrong']}",r['blend_changes']['strict_error_fixed'],r['blend_changes']['formerly_right_lost'],effect(r['blend_vs_tieonly'])] for k,r in out.items()])+'</details>'
    text=REPORT.read_text();assert '<h2>E14' not in text
    REPORT.write_text(text.replace('<details><summary>Source splits',h+'<details><summary>Source splits'))
if __name__=='__main__':main()
