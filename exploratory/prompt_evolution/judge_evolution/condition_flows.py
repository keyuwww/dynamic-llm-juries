"""One end-to-end diagram from initial candidate calls to frozen C0–C3 tests."""
from html import escape as esc
from pathlib import Path
from method_style import COLORS

def render_condition_flows():
    svg=['<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 1200 1810" role="img" aria-labelledby="workflow-title workflow-desc" style="width:100%;min-width:1000px;height:auto"><title id="workflow-title">Entire experiment: initial calls, evolution, selection, and C0–C3 evaluation</title><desc id="workflow-desc">Development judges are scored using search labels; 120B edits instructions for two rounds. Validation selects procedures, which freeze before testing. Four separate test branches compare standard, selected rubric, manual workflow and selected workflow.</desc><defs><marker id="flow-arrow" viewBox="0 0 10 10" refX="9" refY="5" markerWidth="7" markerHeight="7" orient="auto-start-reverse"><path d="M 0 0 L 10 5 L 0 10 z" fill="#66778d"/></marker></defs><rect width="1200" height="1810" fill="white"/>']
    def text(x,y,line,size=15,bold=False,color='#172536',anchor='middle'):
        svg.append(f'<text x="{x}" y="{y}" text-anchor="{anchor}" font-family="system-ui, sans-serif" font-size="{size}" font-weight="{700 if bold else 400}" fill="{color}">{esc(line)}</text>')
    def box(x,y,w,h,heading,lines,kind='fixed'):
        palette={'c0':('Standard','#eef1f5'),'c1':('Searched rubric/skill','#e7f6ff'),'c2':('Manual workflow','#e4f5ef'),'c3':('Searched workflow','#f0eaff')}
        fill,stroke=(palette[kind][1],COLORS[palette[kind][0]]) if kind in palette else ('#f4f6f9','#94a3b8')
        svg.append(f'<rect x="{x}" y="{y}" width="{w}" height="{h}" rx="12" fill="{fill}" stroke="{stroke}" stroke-width="1.6"/>')
        text(x+w/2,y+27,heading,16,True)
        for i,l in enumerate(lines):text(x+w/2,y+53+22*i,l,14)
    def arrow(path,dashed=False):svg.append(f'<path d="{path}" fill="none" stroke="#66778d" stroke-width="2" marker-end="url(#flow-arrow)"'+(' stroke-dasharray="7 5"' if dashed else '')+'/>')
    text(600,30,'ONE EXPERIMENT · RUN SEPARATELY FOR BFF AND ALPACAFARM',19,True)
    for x,name,label in [(150,'Standard','C0 · Standard'),(450,'Searched rubric/skill','C1 · Rubric / skill'),(750,'Manual workflow','C2 · Manual workflow'),(1050,'Searched workflow','C3 · Searched workflow')]:text(x,57,label,14,True,COLORS[name])
    box(30,85,535,105,'GIVEN: four hand-written starting candidates',['Standard prompt · checking rubric · structured skill','Manual workflow: solve question first → judge A/B'],'fixed')
    box(635,85,535,105,'GIVEN: search dataset',['Question [Q] + answers [A], [B] + reference labels','32 presentations per benchmark; labels hidden from judge'],'given')
    arrow('M 298 190 V 210 H 470 V 230');arrow('M 902 190 V 210 H 730 V 230')
    box(300,230,600,110,'INITIAL CALLS: 9B executes every starting candidate',['Judge input: fixed instructions + [Q] + [A] + [B]','Single-call candidates: 1 call; manual workflow: 2 calls','Output: A/B verdict + reasons'],'generated')
    arrow('M 600 340 V 380')
    box(300,380,600,100,'LOCAL SCORING: compare verdicts with search labels',['Measure accuracy and cost; retain the candidate population','Select one single-call parent and one workflow parent'],'given')
    arrow('M 600 480 V 520')
    box(300,520,600,125,'EVOLUTION CALL: 120B proposes two revised candidates',['Given: parent instructions + scores + up to 3 errors / 1 correct case','Development labels are allowed in this optimizer feedback','Edited output: one rubric/skill + one two-call workflow','Workflow edits: two prompts + whether call 1 can see A/B'],'search')
    arrow('M 600 645 V 685')
    box(300,685,600,100,'NEW CALLS: 9B executes the two children',['Judge input: edited instructions + the same search items','Output: new A/B verdicts; no current labels given to judge'],'generated')
    arrow('M 900 735 H 1020 V 430 H 900',True)
    text(1035,560,'Repeat scoring',14,True,anchor='start');text(1035,582,'and mutation',14,anchor='start');text(1035,604,'for 2 rounds',14,anchor='start')
    arrow('M 600 785 V 830')
    box(300,830,600,110,'VALIDATION: select instructions, do not mutate',['8 total candidates: 4 seeds + 4 children','Top 2 per family run on 32 separate validation presentations','Select 1 single-call winner and 1 workflow winner'],'search')
    arrow('M 600 940 V 980')
    box(130,980,940,110,'FREEZE THE TEST INSTRUCTIONS — NO MORE EVOLUTION',['C0 standard and C2 manual workflow remain hand-written controls','C1 selected rubric = original manual checklist on BOTH benchmarks (not an evolved child)','C3 selected workflow = generation 2 on BFF / generation 1 on AlpacaFarm'],'search')
    arrow('M 600 1090 V 1125')
    box(300,1125,600,85,'GIVEN: the same held-out questions and A/B for every branch',['Reference labels stay hidden until local scoring; no test-time learning'],'given')
    arrow('M 600 1210 V 1240');svg.append('<path d="M 150 1240 H 1050" stroke="#66778d" stroke-width="2"/>')
    for x in [150,450,750,1050]:arrow(f'M {x} 1240 V 1290')
    box(20,1290,260,145,'C0 · STANDARD · 1 CALL',['FIXED: “Compare A/B”','Given: [Q] + [A] + [B]','Generate verdict + reasons','No search-modified prompt'],'c0')
    box(320,1290,260,145,'C1 · RUBRIC · 1 CALL',['SELECTED: manual checklist','“Check facts / assumptions”','Given: [Q] + [A] + [B]','Generate verdict + reasons'],'c1')
    box(620,1290,260,145,'C2 · MANUAL · CALL 1',['FIXED: “Solve first”','Given: [Q] ONLY','A/B hidden from this call','Generate [evidence]'],'c2')
    box(920,1290,260,145,'C3 · SEARCHED · CALL 1',['EDITED, THEN FROZEN','Given: [Q] + [A] + [B]','“Audit both answers”','Generate [evidence]'],'c3')
    arrow('M 750 1435 V 1470');arrow('M 1050 1435 V 1470')
    box(620,1470,260,145,'C2 · MANUAL · CALL 2',['FIXED: “Judge with evidence”','Given: [Q] + [A] + [B]','+ generated [evidence]','Generate verdict + reasons'],'c2')
    box(920,1470,260,145,'C3 · SEARCHED · CALL 2',['EDITED, THEN FROZEN','Given: [Q] + [A] + [B]','+ generated [evidence]','Generate verdict + reasons'],'c3')
    for x,y in [(150,1435),(450,1435),(750,1615),(1050,1615)]:arrow(f'M {x} {y} V 1660')
    box(20,1660,1160,105,'LOCAL EVALUATION: FOUR SEPARATE DECISIONS — NOT A VOTE OR MERGE',['Score each branch against hidden reference labels; compare accuracy, rescues/spoils and runtime cost','9B and 120B: C0, C1, C2, C3.  4B transfer in this original baseline: C0, C1, C3.','No 120B optimizer calls occur inside the small-model test workflows.'],'generated')
    svg.append('</svg>');image=''.join(svg)
    path=Path(__file__).resolve().parent/'results/baseline_v3/figures/entire-experiment-flow.svg';path.parent.mkdir(parents=True,exist_ok=True);path.write_text(image)
    return '<h2>The entire experiment in one flowchart</h2><p>Follow the chart from top to bottom: initial judge calls → scoring → evolution calls → validation → frozen C0–C3 branches. Method colors match every result chart: <b>gray = C0</b>, <b>cyan = C1</b>, <b>teal = C2</b>, and <b>purple = C3</b>. Development and shared data/scoring boxes are neutral; their labels identify what is given, edited or generated. Instructions are edited or selected offline, then frozen. The labels are short illustrations; verbatim prompts remain in the expandable appendix.</p><div class="card scroll">'+image+'</div><p><a href="../experiments/judge_evolution/results/baseline_v3/figures/entire-experiment-flow.svg">Open or download the full-size flowchart</a>. Compare <b>C1 with C0</b> for one-call instruction changes, and <b>C3 with C2</b> for searched versus hand-written two-call workflows. C3 versus C0 also adds an extra call.</p>'
