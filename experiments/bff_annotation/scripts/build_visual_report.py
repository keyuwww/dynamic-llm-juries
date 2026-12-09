"""Render static SVG/HTML from canonical Parquet; pyarrow plus standard library."""
from pathlib import Path
from collections import Counter, defaultdict
import argparse, hashlib, html, json
import pyarrow.parquet as pq

parser = argparse.ArgumentParser(description=__doc__)
parser.add_argument('--root', type=Path, default=Path(__file__).resolve().parent.parent)
parser.add_argument('--output', type=Path)
args = parser.parse_args()
root = args.root
out = args.output or root/'final/visual_report'
out.mkdir(parents=True, exist_ok=True)
tables = root/'final/tables'
def load(name):
    return pq.read_table(tables/(name+'.parquet')).to_pylist()

questions = load('questions_annotated')
responses = load('responses_with_human_outcomes')
metrics = {r['model']:r for r in load('model_accuracy_comparison')}
summaries = load('model_capability_summaries')
models = ['gpt-4o','phi-4','llama-3.3-70b','qwen2.5-7b','yi1.5-34b-16k','gemma-2-2b']
names = ['GPT-4o','Phi-4','Llama 3.3 70B','Qwen 2.5 7B','Yi 1.5 34B','Gemma 2 2B']
domains = ['accounting_reporting','investments_valuation','corporate_finance','banking_insurance','taxation']
domain_names = ['Accounting / reporting','Investments / valuation','Corporate finance','Banking / insurance','Taxation']
lookup = {(r['model'],r['feature'],r['value']):r for r in summaries if r['evaluation_subset']=='all_descriptive'}
assert len(questions)==160 and len(responses)==960
BLUE, TEAL, ORANGE, RED, INK, GRAY = '#2457a7','#087e8b','#bd6c20','#b5504f','#172b45','#69788a'

class Figure:
    def __init__(self, width, height, title, subtitle):
        self.width, self.height = width, height
        self.items = [f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {width} {height}" role="img" aria-labelledby="title desc">',
                      f'<title id="title">{html.escape(title)}</title><desc id="desc">{html.escape(subtitle)}</desc>',
                      f'<rect width="{width}" height="{height}" fill="#ffffff"/>']
        self.text(30,36,title,24,weight=600)
        self.text(30,64,subtitle,14,color=GRAY)
    def text(self,x,y,s,size=14,color=INK,anchor='start',weight=400):
        self.items.append(f'<text x="{x}" y="{y}" fill="{color}" font-family="Arial,sans-serif" font-size="{size}" font-weight="{weight}" text-anchor="{anchor}">{html.escape(str(s))}</text>')
    def rect(self,x,y,w,h,color):
        self.items.append(f'<rect x="{x}" y="{y}" width="{w}" height="{h}" fill="{color}"/>')
    def line(self,x1,y1,x2,y2,color='#dce3ed'):
        self.items.append(f'<path d="M{x1},{y1} L{x2},{y2}" stroke="{color}" stroke-width="1"/>')
    def circle(self,x,y,r,color):
        self.items.append(f'<circle cx="{x}" cy="{y}" r="{r}" fill="{color}"/>')
    def save(self,name):
        text='\n'.join(self.items+['</svg>'])
        (out/(name+'.svg')).write_text(text)
        return text

figures = []
def finish(fig, stem, takeaway, caveat):
    svg=fig.save(stem)
    figures.append(dict(stem=stem,title=fig.items[1].split('</title>')[0].split('>')[-1],svg=svg,takeaway=takeaway,caveat=caveat))

# 1. Question coverage: domain counts and demand bands, not realized hardness.
f=Figure(1100,400,'01  What does BFF test?','160 question turns / 80 conversations. Categories and demand bands are added AI-authored metadata.')
counts=Counter(q['primary_domain'] for q in questions)
for i,(d,label) in enumerate(zip(domains,domain_names)):
    y=115+i*44
    f.text(30,y+19,label,14)
    f.rect(230,y,counts[d]*4.2,26,BLUE)
    f.text(240+counts[d]*4.2,y+19,f'{counts[d]} turns ({counts[d]/160:.1%})',13)
f.text(730,110,'Descriptive demand band',16,weight=600)
bands=Counter(q['overall_difficulty_1_5'] for q in questions)
for band in range(1,6):
    x=735+(band-1)*64; h=bands[band]*2.6
    f.rect(x,305-h,39,h,TEAL)
    f.text(x+19,294-h,bands[band],14,anchor='middle')
    f.text(x+19,329,band,14,anchor='middle')
f.text(30,379,'Task tags overlap: calculate 92; apply rule 49; compare 40. Highest band contains only five turns.',14,color=GRAY)
finish(f,'01_benchmark_profile','The dataset is finance-specific and unevenly distributed; accounting and investments dominate.','Demand bands summarize five ordinal scores; they are not empirically measured difficulty.')

# 2. Three rates shown separately with the exact numerator / denominator.
f=Figure(1100,480,'02  The same answers yield different accuracy percentages','Historical candidate answering results — not judge agreement, contemporary model runs or routing performance.')
series=[('Original paper: known-correct / 160','original_paper_correct_count','original_paper_denominator',BLUE),
        ('Cleaned: correct / known labels','comparable_correct_count','comparable_binary_consensus_count',TEAL),
        ('Shared cases: correct / 69','shared_complete_case_correct_count','shared_complete_case_count',ORANGE)]
for i,(label,_,_,color) in enumerate(series):
    f.circle(38+i*350,96,5,color); f.text(50+i*350,101,label,13)
for tick in range(0,101,20):
    x=240+tick*6.1; f.line(x,125,x,420); f.text(x,445,f'{tick}%',12,anchor='middle',color=GRAY)
for i,(model,name) in enumerate(zip(models,names)):
    y=143+i*49; f.text(30,y+6,name,15,weight=600 if i==0 else 400)
    for j,(_,num,den,color) in enumerate(series):
        k,n=metrics[model][num],metrics[model][den]; yy=y+(j-1)*12
        f.circle(240+k/n*610,yy,5,color)
        f.text(880+j*70,yy+4,f'{k}/{n}',11,color=color)
f.text(30,473,'Ambiguous labels stay in the original denominator; cleaned known-label subsets differ; shared cases change the task mix.',13,color=GRAY)
finish(f,'02_accuracy_denominators','GPT-4o leads all three overall comparisons, but 68.1%, 80.0% and 73.9% answer different questions.','Do not interpret the higher cleaned percentage as model improvement; it reflects exclusions and denominator changes.')

def color_for(rate):
    if rate is None: return '#eff2f5'
    start=(238,244,252); end=(26,87,154)
    return '#'+''.join(f'{round(a+(b-a)*rate):02x}' for a,b in zip(start,end))

# 3. Domain heatmap with support counts in every cell.
domain_denominators={d:lookup[(models[0],'primary_domain',d)]['response_count'] for d in domains}
assert sum(domain_denominators.values())==158
for model in models:
    for d in domains:
        r=lookup[(model,'primary_domain',d)]
        assert r['response_count']==domain_denominators[d]
        comparable=[v for v in responses if v['model']==model and v['primary_domain']==d and v['comparable_to_question_annotation']]
        k=sum(v['human_correct_binary'] is True for v in comparable)
        assert len(comparable)==r['response_count'] and k==r['correct_count']
f=Figure(1100,545,'03  Strengths vary by domain — but sparse cells are not certificates','Fixed-denominator accuracy: correct / all comparable questions. Not sure and no majority score 0; * marks n < 20.')
xs=[230+i*162 for i in range(5)]
for x,label in zip(xs,['Accounting /','Investments /','Corporate','Banking /','Taxation']): f.text(x+77,106,label,14,anchor='middle')
for x,label in zip(xs,['reporting','valuation','finance','insurance','']): f.text(x+77,126,label,14,anchor='middle')
for i,(model,name) in enumerate(zip(models,names)):
    y=145+i*54; f.text(30,y+29,name,15)
    for x,d in zip(xs,domains):
        r=lookup[(model,'primary_domain',d)]; k,n=r['correct_count'],r['response_count']; rate=k/n if n else None
        f.rect(x,y,155,49,color_for(rate)); color='#ffffff' if rate is not None and rate>=.65 else INK
        f.text(x+77,y+20,f'{rate:.0%}'+('*' if n<20 else ''),15,color,anchor='middle',weight=600)
        f.text(x+77,y+39,f'{k}/{n}',12,color,anchor='middle')
f.text(30,508,'Taxation: GPT-4o 4/12 (33%) versus Gemma 7/12 (58%). Same questions, but only six tax conversations.',14,color=GRAY)
f.text(30,532,'Color scale: 0% (pale) to 100% (dark). Counts are more informative than a sparse-cell ranking.',13,color=GRAY)
finish(f,'03_domain_accuracy','GPT-4o leads four domains; every model uses the same question denominator within each domain.','Not sure and no-majority outcomes count as incorrect for this score, not as relabeled human ground truth. Two corporate-finance turns are excluded for all models due to the source-history exception. Small samples are not capability certificates.')

# 4. Every demand aspect shown at once, same color scale, observed support visible.
aspects=[('knowledge_0_3','Specialist knowledge'),('numerical_execution_0_3','Numerical execution'),('rule_application_0_3','Rule application'),('information_integration_0_3','Information integration'),('conversation_dependence_0_3','Conversation dependence')]
f=Figure(1100,1150,'04  Demand-specific answering profiles','All five dimensions, levels 0–3. Percent plus correct / known labels; * marks n < 20. Same 0–100% color scale.')
for a,(feature,title) in enumerate(aspects):
    x0=30+(a%2)*545; y0=102+(a//2)*335
    f.text(x0,y0,title,18,weight=600)
    for level in range(4): f.text(x0+195+level*77,y0+25,f'Level {level}',12,anchor='middle')
    for i,(model,name) in enumerate(zip(models,names)):
        yy=y0+36+i*41; f.text(x0,yy+24,name,13)
        for level in range(4):
            r=lookup.get((model,feature,str(level))); k,n=(r['correct_count'],r['binary_consensus_count']) if r else (0,0)
            rate=k/n if n else None; x=x0+157+level*77
            f.rect(x,yy,72,36,color_for(rate)); color='#fff' if rate is not None and rate>=.65 else INK
            f.text(x+36,yy+15,f'{rate:.0%}'+('*' if n<20 else '') if rate is not None else 'n/a',12,color,anchor='middle')
            f.text(x+36,yy+30,f'{k}/{n}',11,color,anchor='middle')
f.text(630,850,'Read these as descriptive associations.',17,weight=600)
f.text(630,886,'Numerical demand is a strong visible pattern:',14)
f.text(630,911,'GPT-4o: 53/55 at level 0 → 7/15 at level 3.',14)
f.text(630,952,'Aspects overlap; confounding is not controlled.',14,color=GRAY)
f.text(630,977,'Some high-level cells have very few labels.',14,color=GRAY)
f.text(630,1002,'No aspect–correctness correlation or regression',14,color=GRAY)
f.text(630,1027,'is established by these heatmaps.',14,color=GRAY)
f.text(30,1130,'Question-demand vectors are AI-authored and not independently expert-validated. Consult the rubric for each level.',14,color=GRAY)
finish(f,'04_aspect_profiles','Higher numerical demand coincides with lower observed accuracy; the five-dimensional vector gives more detail than a single difficulty band.','These are observational subgroup rates, not causal effects, fitted predictors or capability certificates.')

# 5. Rescue counts use a fixed set of 27 errors, with ambiguity displayed explicitly.
by=defaultdict(dict)
for r in responses: by[r['question_key']][r['model']]=r
errors=[r for r in responses if r['model']=='gpt-4o' and r['comparable_to_question_annotation'] and r['human_correct_binary'] is False]
assert len(errors)==27
keys={r['question_key'] for r in errors}
others=[m for m in models if m!='gpt-4o']
rescue={m:Counter('correct' if by[k][m]['human_correct_binary'] is True else 'incorrect' if by[k][m]['human_correct_binary'] is False else 'ambiguous' for k in keys) for m in others}
any_correct=sum(any(by[k][m]['human_correct_binary'] is True for m in others) for k in keys)
assert any_correct==9 and rescue['qwen2.5-7b']['correct']==5
f=Figure(1100,465,'05  Other models can rescue some GPT-4o errors, not most','27 cleaned GPT-4o errors. Other-model outcomes below refer to those exact same 27 question turns.')
for i,(d,label) in enumerate(zip(domains,domain_names)):
    n=sum(r['primary_domain']==d for r in errors); y=116+i*46
    f.text(30,y+19,label,13); f.rect(222,y,n*18,25,BLUE); f.text(230+n*18,y+19,n,14)
f.text(30,365,'GPT-4o error distribution',14,weight=600)
for i,(model,name) in enumerate(zip(others,names[1:])):
    y=116+i*46; f.text(515,y+19,name,13); x=670
    for key,color in [('correct',TEAL),('incorrect',RED),('ambiguous','#cbd3de')]:
        n=rescue[model][key]; w=n*13
        if n:
            f.rect(x,y,w,25,color); f.text(x+w/2,y+18,n,12,'#fff' if key!='ambiguous' else INK,anchor='middle'); x+=w
for i,(label,color) in enumerate([('Correct',TEAL),('Incorrect',RED),('Ambiguous','#cbd3de')]):
    f.rect(515+i*150,352,12,12,color); f.text(534+i*150,363,label,13)
f.text(30,413,'At least one alternative is correct on 9/27 errors (33.3%); 18/27 have no confirmed-correct alternative.',17,weight=600)
f.text(30,445,'On the separate shared 69-question subset: GPT-4o 51/69; retrospective any-model oracle 57/69. Not deployable routing.',13,color=GRAY)
finish(f,'05_error_rescue','Qwen and Yi each rescue five GPT-4o errors; rescues overlap. None of the alternatives rescues the five corporate-finance errors.','A retrospective correct alternative does not tell a live router when GPT-4o is wrong. Answer rescue is not judge reliability.')

# 6. Non-disjoint audit measures kept in separate panels.
assert sum(r['binary_consensus_available'] for r in responses)==808
assert Counter(q['review_priority'] for q in questions)==Counter(none=84,normal=67,high=9)
assert sum(r['one_point_change_can_alter_band'] for r in load('composite_score_sensitivity'))==96
f=Figure(1100,365,'06  Reproducible outputs do not imply validated annotations','Three different audit questions; do not combine these counts or interpret every flag as a defect.')
panels=[('Human response labels',960,[('Known binary',808,TEAL),('Ambiguous',152,'#cbd3de')]),
        ('Question review flags',160,[('No flag',84,TEAL),('Normal priority',67,ORANGE),('High priority',9,RED)]),
        ('One-point band sensitivity',160,[('Band stable',64,TEAL),('Can change band',96,ORANGE)])]
for i,(title,total,parts) in enumerate(panels):
    x=30+i*360; f.text(x,113,title,17,weight=600); xx=x
    for label,n,color in parts:
        w=310*n/total; f.rect(xx,136,w,37,color); xx+=w
    for j,(label,n,color) in enumerate(parts):
        y=207+j*30; f.rect(x,y-12,11,11,color); f.text(x+20,y,f'{label}: {n}/{total} ({n/total:.1%})',13)
f.text(30,311,'Source-history exception: 12/960 responses retained but excluded from cleaned capability analyses.',14,color=GRAY)
f.text(30,343,'All added question labels remain unvalidated by independent experts; 96 sensitive bands do not mean 96 mistakes.',14,color=GRAY)
finish(f,'06_quality_and_sensitivity','Preserve ambiguous labels and interpretation risks; retain aspect vectors rather than relying on fragile band boundaries.','Review flags include conventions and conceptual traps. Sensitivity is a stress test, not an estimated error rate.')

sections=[]
for f in figures:
    sections.append(f'<section><h2>{html.escape(f["title"])}</h2><p class="takeaway">{html.escape(f["takeaway"])}</p>{f["svg"]}<p class="caveat">{html.escape(f["caveat"])}</p></section>')
document='''<!doctype html><html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>BFF qualitative analysis — visual report</title><style>
body{margin:0;background:#f3f5f9;color:#172b45;font:16px/1.6 Arial,sans-serif}main{max-width:1120px;margin:auto;padding:36px 24px}header{margin-bottom:28px}h1{font-size:34px;line-height:1.2}h2{font-size:23px;margin:0 0 12px}section{background:white;padding:24px;margin:24px 0;border-radius:8px}svg{width:100%;height:auto}p{max-width:950px}.takeaway{font-size:18px}.caveat{color:#526174;font-size:14px}a{color:#2457a7}.scope{border-left:4px solid #bd6c20;padding-left:18px}footer{font-size:14px} @media print{body{background:white}main{padding:0}section{break-inside:avoid;border-radius:0;padding:12px 0}a{color:inherit}}@media(max-width:650px){main{padding:20px 10px}section{padding:12px}h1{font-size:28px}}
</style></head><body><main><header><p>BFF-Bench · qualitative analysis · 4 October 2026</p><h1>Where models succeed, fail and complement one another</h1><p>80 conversations, 160 question turns, six candidate models, 960 responses and 2,880 human votes. Visuals summarize the existing released answers and our question-demand metadata.</p><p class="scope"><strong>Scope:</strong> historical answering capability, not LLM-judge agreement. No JEV router, cascade, escalation, independent expert reannotation, regression or new model inference was run for this report.</p></header>'''+''.join(sections)+'''<footer><h2>Evidence and next experiment</h2><p>Use the 48/16/16 conversation-preserving train/calibration/test split. These figures use all_descriptive data and are not training certificates. Fit a small demand-aware answering predictor only on training data; collect separate judge verdict/reasoning records before testing JEV-mediated escalation.</p><p>Wilson intervals in the underlying tables assume independent turns; no inferential uncertainty is claimed by these descriptive plots. Both turns share conversation context, known-label subsets differ and the highest demand band contains only five questions.</p><p><a href="../../ANALYSIS_REPORT.md">Detailed findings report</a> · <a href="../../methods/PLAN.md">Methodology and data flow</a> · <a href="../../methods/RUBRIC.md">Rubric</a> · <a href="../tables/model_capability_summaries.parquet">Capability data</a></p><p>Sources: kensho/BFFBench and kensho/VERDICTS at pinned revisions recorded in audit/MANIFEST.json. Scores: interactive Codex annotations, exact original model version unrecorded; not independently expert-validated. Original human correctness labels are unchanged. The HTML embeds all figures and needs no network resources.</p></footer></main></body></html>'''
(out/'index.html').write_text(document)
assert len(figures)==6 and all((out/(f['stem']+'.svg')).exists() for f in figures)
manifest=dict(status='passed',figures=6,source_tables_sha256={p.name:hashlib.sha256(p.read_bytes()).hexdigest() for p in sorted(tables.glob('*.parquet'))},
              cleaned_gpt4o_errors=27,any_alternative_correct_on_gpt_errors=9,plot_scope='all_descriptive, historical answering',
              dependency='Python standard library rendering; pyarrow for canonical Parquet input',human_validation=False,
              domain_accuracy_metric='correct / all comparable questions; ambiguous outcomes score 0',
              domain_denominators=domain_denominators,domain_denominators_equal_across_models=True)
(out/'FIGURE_MANIFEST.json').write_text(json.dumps(manifest,indent=2)+'\n')
print(json.dumps(dict(status='passed',output=str(out),figures=6,cleaned_gpt4o_errors=27,any_alternative_correct=9),indent=2))
