"""Render actual saved candidate ancestry, with editorial one-sentence summaries."""
from html import escape
from textwrap import wrap

SEEDS={
 'standard':'Compare A/B directly, prioritizing correctness and instruction following.',
 'manual_rubric':'Check facts, assumptions, units and calculations before choosing.',
 'manual_skill':'Independently verify the decisive requirement and examine the opposing case.',
 'manual_workflow':'Derive evidence from the question alone, then compare A/B against it.'}
SUMMARIES={
 'bffpair':{
 'g1_single':'Recompute central numbers and distinguish decisive errors from minor issues.',
 'g2_single':'Check finance formulas and standards, prioritizing errors that change the outcome.',
 'g1_workflow':'Build a question-only formula checklist, then recalculate critical answer claims.',
 'g2_workflow':'Inspect A/B claims first and recompute them before final adjudication.'},
 'alpacafarm':{
 'g1_single':'Prioritize correctness and completeness, using style only to break ties.',
 'g2_single':'Apply an explicit correctness-first hierarchy and prefer concise answers on ties.',
 'g1_workflow':'Inspect A/B requirements and claims, then adjudicate with correctness first.',
 'g2_workflow':'Turn evidence into explicit weighted scores for correctness, completeness and style.'}}

def render_lineages(candidates,history,frozen,out):
 html=['<h2>Actual candidate lineage: what was proposed and selected</h2><p>Arrows show the actual parent used for each mutation. Each box summarizes one defining instruction in one sentence; these are editorial summaries, not full prompts. Fill colors identify the original seed family and all its descendants. Solid green outlines mark final winners; dashed orange outlines mark selected mutation parents. Parent badges specify the rounds.</p>']
 for bench,title in [('bffpair','BFF pairwise'),('alpacafarm','AlpacaFarm')]:
  cs=candidates[bench];winners={c['id'] for c in frozen[bench]['winners'].values()}
  palette={'standard':('#f0f2f5','#667385'),'manual_rubric':('#e8f3fc','#2c6490'),'manual_skill':('#e6f4ef','#347564'),'manual_workflow':('#f1eafa','#79549a')}
  def family(cid):
   while cs[cid].get('parent'):cid=cs[cid]['parent']
   return palette[cid]
  pos={'standard':(30,120),'manual_rubric':(30,285),'manual_skill':(30,450),'manual_workflow':(30,710),'g1_single':(460,285),'g2_single':(890,285),'g1_workflow':(460,710),'g2_workflow':(890,710)}
  svg=[f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 1260 965" role="img" aria-labelledby="{bench}-lineage-title" style="width:100%;height:auto;min-width:1050px"><title id="{bench}-lineage-title">{title}: actual prompt and workflow family tree</title><defs><marker id="{bench}-lineage-arrow" viewBox="0 0 10 10" refX="9" refY="5" markerWidth="6" markerHeight="6" orient="auto"><path d="M0 0L10 5L0 10Z" fill="#6b7280"/></marker></defs><rect width="1260" height="965" fill="white"/>']
  def text(x,y,t,size=17,bold=False,color='#20252b',anchor='start'):
   svg.append(f'<text x="{x}" y="{y}" text-anchor="{anchor}" font-family="system-ui, sans-serif" font-size="{size}" font-weight="{700 if bold else 400}" fill="{color}">{escape(t)}</text>')
  text(30,34,title+' — observed evolutionary family tree',26,True)
  for x,cid,label in [(30,'standard','Standard family'),(300,'manual_rubric','Rubric family'),(570,'manual_skill','Skill family'),(840,'manual_workflow','Workflow family')]:
   fill,col=palette[cid];svg.append(f'<rect x="{x}" y="51" width="15" height="15" fill="{fill}" stroke="{col}"/>');text(x+23,64,label,16,color=col)
  text(30,85,'OUTLINES: solid green = final winner; dashed orange = selected mutation parent; both can apply.',15,color='#525d68')
  for x,label in [(30,'Initial hand-written seeds'),(460,'Round 1: one child per track'),(890,'Round 2: one child per track')]:text(x,110,label,18,True)
  # Draw edges first so they pass behind the candidate boxes.
  for cid,c in cs.items():
   if not c.get('parent'):continue
   px,py=pos[c['parent']];x,y=pos[cid]
   if x-px>500:
    route=py+151;d=f'M{px+340} {py+68}H{px+365}V{route}H{x-25}V{y+68}H{x}'
   else:d=f'M{px+340} {py+68}H{x}'
   edge_color=family(cid)[1]
   svg.append(f'<path d="{d}" fill="none" stroke="{edge_color}" stroke-width="1.7" marker-end="url(#{bench}-lineage-arrow)"/>')
  for cid,c in cs.items():
   x,y=pos[cid];selected=cid in winners;fill,col=family(cid)
   rounds=sorted({v['generation'] for v in cs.values() if v.get('parent')==cid})
   stroke='#21834e' if selected else col
   svg.append(f'<rect x="{x}" y="{y}" width="340" height="137" rx="3" fill="{fill}" stroke="{stroke}" stroke-width="{3 if selected else 1.1}"/>')
   if rounds:
    svg.append(f'<rect x="{x-4}" y="{y-4}" width="348" height="145" rx="5" fill="none" stroke="#bf701f" stroke-width="2" stroke-dasharray="6 4"/>')
   text(x+13,y+25,cid,19,True,col)
   summary=SEEDS.get(cid) or SUMMARIES[bench][cid]
   for i,line in enumerate(wrap(summary,43)):text(x+13,y+50+19*i,line,16)
   scores={r['phase']:r for r in history if r['bench']==bench and r['candidate']==cid}
   val=f'{100*scores["validation"]["accuracy"]:.1f}%' if 'validation' in scores else 'not shortlisted'
   text(x+13,y+105,f'Search {100*scores["search"]["accuracy"]:.1f}% · validation {val}',15,color='#525d68')
   rounds=sorted({v['generation'] for v in cs.values() if v.get('parent')==cid})
   tags=([('Parent: R'+', R'.join(map(str,rounds)))] if rounds else [])+(['FINAL WINNER'] if selected else [])
   text(x+13,y+126,' · '.join(tags) if tags else 'Retained; not selected as a parent or winner',14,True,'#39745b' if selected else '#9b5a25' if rounds else '#6d747c')
  text(30,634,'SINGLE-CALL TRACK',18,True,'#356581')
  svg.append('<path d="M30 650H1230" stroke="#d8dde2"/>')
  text(30,686,'TWO-CALL TRACK',18,True,'#356581')
  text(30,898,'Parent choice: highest accuracy on the same 32 search comparisons; lower cost breaks ties.',17)
  text(30,925,'Final winner: highest accuracy among the shortlist on a separate 32 validation comparisons.',17)
  text(30,951,'No children are discarded during evolution. A round-2 child may descend directly from an initial seed.',16,color='#626a73')
  svg.append('</svg>');figure=''.join(svg);(out/f'{bench}-candidate-lineage.svg').write_text(figure)
  html.append('<div class="card" style="overflow-x:auto">'+figure+'</div>')
 html.append('<p class="muted">The BFF round-2 workflow includes an unsupported discount-rate assumption; the AlpacaFarm workflow emphasizes correctness over subjective preferences. Full instructions and mutation rationales remain available in the expandable candidate sections above.</p>')
 return ''.join(html)
