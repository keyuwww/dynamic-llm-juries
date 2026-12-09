"""Two count-explicit diagrams of the implemented evolutionary populations."""
from html import escape

def diagram(workflow=False):
    name='Two-call pipeline' if workflow else 'Single-call prompt'
    tag='workflow' if workflow else 'prompt'
    start=1 if workflow else 3
    blue='#356581';orange='#b56520';green='#39745b';gray='#6d747c'
    svg=[f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 2220 620" role="img" aria-labelledby="{tag}-title" style="width:100%;height:auto;min-width:1400px"><title id="{tag}-title">{name} evolution: retained and newly generated candidate counts at each stage</title><defs><marker id="{tag}-arrow" viewBox="0 0 10 10" refX="9" refY="5" markerWidth="6" markerHeight="6" orient="auto"><path d="M0 0L10 5L0 10Z" fill="#343a40"/></marker></defs><rect width="2220" height="620" fill="white"/>']
    def text(x,y,value,size=18,bold=False,color='#20252b',anchor='middle'):
        svg.append(f'<text x="{x}" y="{y}" text-anchor="{anchor}" font-family="system-ui, sans-serif" font-size="{size}" font-weight="{700 if bold else 400}" fill="{color}">{escape(value)}</text>')
    def stack(x,y,n,label,color,fill):
        if n:
            for i in range(n-1,0,-1):
                d=i*5;svg.append(f'<rect x="{x+d}" y="{y-d}" width="105" height="105" fill="white" stroke="{color}" stroke-width="1"/>')
            svg.append(f'<rect x="{x}" y="{y}" width="105" height="105" fill="{fill}" stroke="{color}" stroke-width="1.6"/>')
            text(x+52.5,y+47,str(n),30,True,color)
            for j in range(3):svg.append(f'<path d="M{x+23} {y+72+j*7}H{x+82-j*9}" stroke="{color}" stroke-opacity=".35" stroke-width="1"/>')
        else:
            svg.append(f'<rect x="{x}" y="{y}" width="105" height="105" fill="white" stroke="#c3c8cd" stroke-width="1" stroke-dasharray="4 4"/>')
            text(x+52.5,y+58,'0',30,False,gray)
        text(x+52.5,y+131,label,17,True,color)
    text(30,34,('b' if workflow else 'a')+'  '+name+' evolution',27,True,anchor='start')
    text(30,65,'Per benchmark · all earlier candidates remain saved · one new child per mutation round',18,anchor='start',color=gray)
    for x,color,fill,label in [(30,blue,'#edf4f8','Retained from preceding stage'),(480,orange,'#fff2e5','Newly generated in this round'),(950,green,'#edf6f0','Selected from existing candidates')]:
        svg.append(f'<rect x="{x}" y="87" width="17" height="17" fill="{fill}" stroke="{color}"/>');text(x+27,102,label,17,anchor='start',color=color)
    xs=[30,540,1050,1560,1890]
    stages=[('Initialization',start,0,'Initial seeds',gray,'#f4f5f6',f'{start} initial candidates','Hand-written starting procedures'),('After mutation 1',start,1,'Retained',blue,'#edf4f8',f'{start} retained + 1 new = {start+1}','Best search parent → one 120B edit'),('After mutation 2',start+1,1,'Retained',blue,'#edf4f8',f'{start+1} retained + 1 new = {start+2}','Best current parent → one 120B edit'),('Validation',2,0,'Shortlisted',green,'#edf6f0','2 existing candidates; 0 new',f'Evaluate on separate 32 comparisons'),('Frozen winner',1,0,'Selected',green,'#edf6f0','1 existing candidate; 0 new','Best validation accuracy → freeze')]
    for x,(title,old,new,label,col,fill,total,note) in zip(xs,stages):
        text(x+140,146,title,22,True)
        svg.append(f'<rect x="{x}" y="164" width="280" height="221" fill="white" stroke="#d4d9de" stroke-width="1"/>')
        stack(x+20,202,old,label,col,fill);stack(x+158,202,new,'New',orange,'#fff2e5')
        text(x+140,366,total,19,True)
        text(x+140,417,note,17)
    def connect(x1,x2):
        svg.append(f'<path d="M{x1} 274H{x2}" fill="none" stroke="#343a40" stroke-width="1.5" marker-end="url(#{tag}-arrow)"/>')
    for i,x in enumerate([340,850],1):
        text(x+85,146,f'Mutation {i}',21,True,orange)
        svg.append(f'<rect x="{x}" y="164" width="170" height="221" fill="#fff8f0" stroke="{orange}" stroke-width="1.3"/>')
        for j,line in enumerate(['Select best parent','by search accuracy','on 32 comparisons','↓','120B reads feedback','and edits instructions','↓','Propose 1 child']):
            text(x+85,189+j*24,line,16,j in [0,7],orange if j==7 else '#20252b')
        connect(xs[i-1]+287,x-8);connect(x+177,xs[i]-8)
        text(x+85,416,'1 proposal per track',16,True,orange)
    connect(xs[2]+287,xs[3]-8)
    text(1445,244,'Top 2 by search accuracy',17,True,blue)
    text(1445,306,'No new proposal',16,color=gray)
    connect(xs[3]+287,xs[4]-8)
    text(1700,445,f'{start} others remain saved',16,color=gray)
    text(2030,445,'Other candidates remain saved',16,color=gray)
    svg.append(f'<path d="M30 445V454H1330V445" fill="none" stroke="{blue}" stroke-width="1.2"/>')
    text(680,481,'SEARCH: 9B scores each child on the same 32 comparisons; all '+str(start+2)+' candidates remain eligible.',18,color=blue)
    text(1855,481,'Separate 32 validation comparisons select 1 winner.',18,color=green)
    text(30,520,'Each round: select ONE existing parent → 120B proposes ONE child → score the child → retain parent and child, even if the child is worse.',19,True,anchor='start')
    note='Initial seed: question-only evidence → A/B adjudication.' if workflow else 'Initial seeds: standard, checking rubric, structured skill. Standard is excluded from the validation shortlist.'
    text(30,553,note,17,anchor='start')
    text(30,580,'The completed run supplies up to 3 incorrect + 1 correct search examples to the optimizer. One shared 120B call proposes one child for each track.',17,anchor='start',color=gray)
    text(30,607,'Stacks count candidates, not calls. Lower cost breaks accuracy ties. Final selection uses validation accuracy; the held-out test never selects a winner.',17,anchor='start',color=gray)
    svg.append('</svg>')
    return ''.join(svg)

def render_children(workflow,candidates,history,frozen):
    family='workflow' if workflow else 'single'
    color='#8554cb' if workflow else '#238bbd'
    sections=['<div class="generated-children"><p><b>Explore the actual children generated in this track:</b></p>']
    for bench,title in [('bffpair','BFF pairwise'),('alpacafarm','AlpacaFarm')]:
        winner=frozen[bench]['winners'][family]['id']
        sections.append(f'<details style="border-left:3px solid {color};padding-left:14px"><summary>{title} — generated children</summary>')
        children=sorted((c for c in candidates[bench].values() if c['family']==family and c['generation']>0),key=lambda c:c['generation'])
        for child in children:
            cid=child['id'];rows=[r for r in history if r['bench']==bench and r['candidate']==cid]
            search=next(r for r in rows if r['phase']=='search')
            validation=next((r for r in rows if r['phase']=='validation'),None)
            validation_text=f'{100*validation["accuracy"]:.2f}% ({validation["n"]} presentations)' if validation else 'Not shortlisted; not evaluated'
            selected='Selected final winner' if cid==winner else 'Not selected as final winner'
            sections.append(f'<details style="margin-left:12px"><summary>Round {child["generation"]} child: {escape(cid)} — {selected}</summary><p><b>Parent:</b> <code>{escape(child["parent"])}</code> → <b>child:</b> <code>{escape(cid)}</code>. <b>Search accuracy:</b> {100*search["accuracy"]:.2f}% ({search["n"]} presentations). <b>Validation:</b> {validation_text}.</p>')
            sections.append('<p><b>Optimizer’s stated reason for the edit:</b> '+escape(child.get('change_rationale','Not recorded'))+'</p>')
            if workflow:
                access='question + responses A/B' if child['flow']=='pair_first' else 'question only'
                sections.append(f'<p><b>Call 1 input:</b> {access}. <b>Call 2 input:</b> question + A/B + generated evidence.</p><details><summary>Call 1 — generated evidence prompt</summary><pre>'+escape(child['first'])+'</pre></details><details><summary>Call 2 — generated judgment prompt</summary><pre>'+escape(child['final'])+'</pre></details>')
            else:
                sections.append('<details><summary>Generated single-call prompt</summary><pre>'+escape(child['final'])+'</pre></details>')
            sections.append('</details>')
        sections.append('</details>')
    sections.append('</div>')
    return ''.join(sections)

def render_evolution_flows(out,candidates,history,frozen):
    out.mkdir(parents=True,exist_ok=True)
    diagrams=[]
    for workflow in [False,True]:
        svg=diagram(workflow)
        (out/('workflow-evolution-logic.svg' if workflow else 'prompt-evolution-logic.svg')).write_text(svg)
        diagrams.append('<div class="card" style="overflow-x:auto">'+svg+'</div>')
        diagrams.append(render_children(workflow,candidates,history,frozen))
    return '''<h2>Evolution step by step: two separate search tracks</h2>
<p><b>3 → 4 → 5 prompt candidates; 1 → 2 → 3 workflow candidates.</b> Each track adds just one child per round. Search-set scoring selects parents; <u>validation occurs only after both rounds</u>. This process runs separately for BFF and AlpacaFarm.</p>'''+''.join(diagrams)+'''
<p class="muted">The tracks share the same datasets and 9B executor. Each round uses one 120B call containing both parents’ feedback and requesting two children, one per track. These are separately selected populations, not fully isolated optimizer experiments. Feedback uses up to three errors and one correct case per parent: a pilot heuristic, not a validated optimum.</p>
<h3>Tiny examples: which prompt areas can change?</h3>
<p>Illustrative edits below; the exact saved candidate prompts appear later in this report.</p>
<div class="scroll"><table><thead><tr><th>Editable area</th><th>Before → possible edit</th></tr></thead><tbody>
<tr><td>Single-call judging instructions</td><td>“Compare A and B.” → “Recompute decisive numerical claims before comparing.”</td></tr>
<tr><td>Workflow call 1: evidence instructions</td><td>“Derive a reference solution.” → “List and verify claims made by A and B.”</td></tr>
<tr><td>Workflow call 1: input access</td><td>Question only → question + A/B (<code>question_first → pair_first</code>).</td></tr>
<tr><td>Workflow call 2: adjudication instructions</td><td>“Use the evidence.” → “Correct evidence mistakes before choosing A/B.”</td></tr>
</tbody></table></div><p><b>Fixed boundaries:</b> benchmark objective, JSON verdict contract, model weights and generation settings. Single-call procedures stay one call; workflows stay two calls. Objective preservation was requested but was not automatically guaranteed.</p>'''
