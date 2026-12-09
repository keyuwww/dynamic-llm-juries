"""Compact static card diagrams for the Markdown prompt genealogy."""
from pathlib import Path
from decimal import Decimal,ROUND_HALF_UP
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
from matplotlib.patches import FancyBboxPatch,FancyArrowPatch,Rectangle

SHORT={
('old','bffpair'):{'standard':'Direct A/B judgment','manual_rubric':'Facts, assumptions, units, arithmetic','manual_skill':'Derive requirements; challenge choice','manual_workflow':'Solve question → judge with evidence','g1_single':'Recompute numbers; rank error impact','g2_single':'Finance criteria + decisive errors','g1_workflow':'Question checklist → verify A/B','g2_workflow':'Recalculate claims → judge errors'},
('old','alpacafarm'):{'standard':'Direct A/B judgment','manual_rubric':'Facts, assumptions, units, arithmetic','manual_skill':'Derive requirements; challenge choice','manual_workflow':'Solve question → judge with evidence','g1_single':'Correctness + completeness first','g2_single':'Rank criteria; concise-answer tie','g1_workflow':'Extract requirements → judge A/B','g2_workflow':'Requirements checklist → weighted score'},
('new','bffpair'):{'original':'Published correctness-only judging','g1_single':'Check errors; choose A on a tie','g2_single':'Short correctness rubric; no A tie','g1_workflow':'Five analysis bullets → judge A/B','g2_workflow':'Shorter analysis → judge; A tie stays'},
('new','alpacafarm'):{'original':'Full guidelines + demonstrations','g1_single':'Strip demos; 3 preference criteria','g2_single':'Same system; revised user guidelines','g1_workflow':'Compare strengths → output preference','g2_workflow':'Same two stages; revised guidelines'}}
NAMES={'standard':'Direct prompt','manual_rubric':'Checklist','manual_skill':'Checking skill','manual_workflow':'Question-first','original':'Paper prompt','g1_single':'Rubric','g2_single':'Rubric','g1_workflow':'Workflow','g2_workflow':'Workflow'}
PALETTE={0:('#eef2f6','#9aa8bb'),1:('#e3f2ff','#5b9fc7'),2:('#eee8ff','#9273bd')}
def render_cards(run,bench,candidates,evaluations,frozen,diagnostic,root):
 by={c['id']:c for c in candidates};children={cid:[] for cid in by};roots=[]
 for c in candidates:
  if c['parent'] is None:roots.append(c['id'])
  else:children[c['parent']].append(c['id'])
 positions={};leaf=0
 def place(cid):
  nonlocal leaf
  if not children[cid]:span=[leaf];leaf+=1
  else:span=[v for k in children[cid] for v in place(k)]
  positions[cid]=(20+310*by[cid]['generation'],147+116*(min(span)+max(span))/2);return span
 for cid in roots:place(cid)
 width=930;height=147+116*(leaf-1)+116
 plt.rcParams.update({'font.family':'DejaVu Sans','svg.fonttype':'none','figure.facecolor':'white'})
 fig=plt.figure(figsize=(width/100,height/100),dpi=180);ax=fig.add_axes([0,0,1,1]);ax.set_xlim(0,width);ax.set_ylim(height,0);ax.axis('off')
 ax.text(20,25,('OLD CUSTOM-SEED SEARCH' if run=='old' else 'NEW PAPER-PROMPT SEARCH')+'  ·  '+('BFF pairwise' if bench=='bffpair' else 'AlpacaFarm'),fontsize=11.5,fontweight='bold',color='#172c43',va='center')
 ax.text(20,49,'9B accuracy: S = search, V = validation, T = test; — = not evaluated.',fontsize=8.5,color='#596b80',va='center')
 for gen in [0,1,2]:
  x=20+310*gen;fill,stroke=PALETTE[gen];ax.add_patch(FancyBboxPatch((x-8,82),286,height-151,boxstyle='round,pad=0,rounding_size=10',facecolor=fill,edgecolor='none',alpha=.38,zorder=0))
  ax.text(x+135,72,['G0 · starting prompts','G1 · generated in round 1','G2 · generated in round 2'][gen],fontsize=9.3,fontweight='bold',ha='center',va='center',color=stroke)
 for c in candidates:
  if c['parent'] is None:continue
  px,py=positions[c['parent']];cx,cy=positions[c['id']];siblings=children[c['parent']];offset=(siblings.index(c['id'])-(len(siblings)-1)/2)*12;sy=py+offset
  if c['generation']-by[c['parent']]['generation']>1:
   rail=px+290;ax.plot([px+270,rail,rail,cx-8],[sy,sy,cy,cy],color='#8a9aaf',lw=1.1,zorder=1);ax.add_patch(FancyArrowPatch((cx-9,cy),(cx,cy),arrowstyle='-|>',mutation_scale=8,lw=1.1,color='#8a9aaf',zorder=1))
  else:ax.add_patch(FancyArrowPatch((px+270,sy),(cx,cy),connectionstyle='arc3,rad=0',arrowstyle='-|>',mutation_scale=8,lw=1.1,color='#8a9aaf',zorder=1))
 selected={c['id'] for c in frozen['winners'].values()};diag={c['id'] for c in diagnostic['winners'].values()} if diagnostic else set()
 for c in candidates:
  cid=c['id'];x,y=positions[cid];fill,stroke=PALETTE[c['generation']];badge=None;dash='solid';lw=1.3
  if cid in selected:stroke='#16835b';badge='RETAINED' if run=='new' and cid=='original' else 'SELECTED';lw=2.4
  elif cid in diag:stroke='#c58b1f';badge='DIAGNOSTIC';lw=2.;dash=(0,(4,2))
  elif cid in ['standard','original'] or (run=='old' and cid=='manual_workflow'):badge='CONTROL'
  card=FancyBboxPatch((x,y-46),270,92,boxstyle='round,pad=0,rounding_size=9',facecolor=fill,edgecolor=stroke,linewidth=lw,linestyle=dash,zorder=2);card.set_gid('node-'+cid);ax.add_patch(card)
  def percentage(phase):
   rs=[r for r in evaluations if r['bench']==bench and r['candidate']==cid and r['phase']==phase and r['model']=='qwen3.5-9b']
   if not rs and phase=='test':rs=[r for r in evaluations if r['bench']==bench and r['candidate']==cid and r['phase']=='diagnostic_test' and r['model']=='qwen3.5-9b']
   return str((Decimal(sum(r['correct'] for r in rs))*100/Decimal(len(rs))).quantize(Decimal('.01'),rounding=ROUND_HALF_UP))+'%' if rs else '—'
  assert percentage('search')!='—'
  ax.text(x+12,y-25,NAMES[cid],fontsize=9.2,fontweight='bold',color='#172c43',va='center',zorder=3)
  ax.text(x+12,y-1,SHORT[(run,bench)][cid],fontsize=8.35,color='#344c67',va='center',zorder=3)
  ax.text(x+12,y+25,'S '+percentage('search')+'   ·   V '+percentage('validation')+'   ·   T '+percentage('test'),fontsize=8.1,fontweight='bold',color='#172c43',va='center',zorder=3)
  if badge:
   badgecolor='#16835b' if cid in selected else '#a86b07' if cid in diag else '#64748b';bw=72 if badge=='DIAGNOSTIC' else 64
   ax.add_patch(FancyBboxPatch((x+270-bw-7,y-38),bw,18,boxstyle='round,pad=0,rounding_size=5',facecolor=badgecolor,edgecolor='none',zorder=3))
   ax.text(x+270-bw/2-7,y-29,badge,fontsize=6.7,fontweight='bold',color='white',va='center',ha='center',zorder=4)
 y=height-47
 for x,color,label in [(20,'#16835b','Green outline: policy winner'),(328,'#c58b1f','Amber dashed: diagnostic choice')]:
  ax.add_patch(Rectangle((x,y-5),11,11,facecolor='white',edgecolor=color,lw=2));ax.text(x+19,y+1,label,fontsize=8.2,color='#344c67',va='center')
 ax.text(20,height-20,'Fill = round; green = selected; amber = diagnostic. Search selects parents; validation selects winners.',fontsize=8.2,color='#596b80',va='center')
 target=root/'docs/assets/judge_prompt_ancestry';target.mkdir(parents=True,exist_ok=True);base=target/f'{run}-{bench}'
 fig.savefig(base.with_suffix('.png'),dpi=180,facecolor='white');fig.savefig(base.with_suffix('.svg'),facecolor='white');plt.close(fig)
 svg=base.with_suffix('.svg');svg.write_text(svg.read_text().replace("font-family: 'DejaVu Sans'",'font-family: Arial, Helvetica, sans-serif'))
 return base
