"""Self-contained SVG procedure diagrams; illustrative, never result plots."""
from html import escape


def robot(x, y, stroke):
    """Small vector model icon: reproducible without an emoji font."""
    return f'''<g transform="translate({x},{y})" aria-label="LLM learning step"><circle cx="15" cy="14" r="20" fill="white" stroke="{stroke}" stroke-width="1"/>
    <path d="M15 1 V5 M8 22 V26 M22 22 V26" stroke="{stroke}" stroke-width="1.8"/>
    <circle cx="15" cy="1" r="2" fill="{stroke}"/>
    <rect x="2" y="6" width="26" height="17" rx="5" fill="white" stroke="{stroke}" stroke-width="1.8"/>
    <circle cx="10" cy="13" r="2" fill="{stroke}"/><circle cx="20" cy="13" r="2" fill="{stroke}"/>
    <path d="M10 18 H20 M-1 11 V18 M31 11 V18" stroke="{stroke}" stroke-width="1.8"/></g>'''


def box(x, y, w, h, lines, fill='#f1f5f9', stroke='#94a3b8', dashed=False, stacked=False, learning=False):
    text = ''.join(f'<tspan x="{x+w/2}" dy="{0 if i==0 else 18}" font-weight="{750 if i==0 else 400}" font-size="{12.5 if i==0 else 12}">{escape(line)}</tspan>' for i, line in enumerate(lines))
    top = y+h/2-(len(lines)-1)*9+5
    backing = ''.join(f'<rect x="{x+offset}" y="{y-offset}" width="{w}" height="{h}" rx="7" fill="white" stroke="{stroke}" stroke-width="1.1"/>' for offset in [10,5]) if stacked else ''
    main = f'<rect x="{x}" y="{y}" width="{w}" height="{h}" rx="7" fill="{fill}" stroke="{stroke}" stroke-width="1.4" {"stroke-dasharray=\"5 4\"" if dashed else ""}/><text x="{x+w/2}" y="{top}" text-anchor="middle" fill="#1e293b">{text}</text>'
    return backing+main+(robot(x+w-22,y-12,stroke) if learning else '')


def arrow(path, prefix, color='#64748b', dashed=False):
    return f'<path d="{path}" fill="none" stroke="{color}" stroke-width="1.8" marker-end="url(#{prefix}-arrow)" {"stroke-dasharray=\"5 4\"" if dashed else ""}/>'


def label(x, y, text, size=12, color='#475569'):
    return f'<text x="{x}" y="{y}" text-anchor="middle" font-size="{size}" fill="{color}">{escape(text)}</text>'


def start(prefix, width, height, title):
    return f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {width} {height}" role="img" aria-label="{escape(title)}" style="font-family:system-ui,sans-serif"><title>{escape(title)}</title><defs><marker id="{prefix}-arrow" viewBox="0 0 10 10" refX="9" refY="5" markerWidth="6" markerHeight="6" orient="auto-start-reverse"><path d="M 0 0 L 10 5 L 0 10 z" fill="#64748b"/></marker></defs>'


def general_loop():
    p='general-loop'
    v=[start(p,1130,610,'Shared experiment loop: search feedback teaches, validation selects, test evaluates frozen winners')]
    v += [box(20,35,245,95,['GIVEN · original paper prompt','Initial 9B calls on','search + validation']),
          box(320,35,225,95,['PROMPT REPOSITORY','Original + evaluated candidates','Validation scores'],'#eff6ff','#0284c7',stacked=True),
          box(610,35,225,95,['SELECT PARENT(S)','Greedy / beam / GEPA-style','Based on validation results'],'#f3e8ff','#9333ea'),
          box(610,200,225,100,['SEARCH FEEDBACK ONLY','Up to 4 labeled examples','9B outputs + observed errors'],'#f1f5f9','#64748b'),
          box(885,200,225,100,['LEARN · 120B mutation call','Read parent + search feedback','Propose edited instructions'],'#fff7ed','#d97706',learning=True),
          box(885,385,225,85,['NEW CANDIDATE PROMPT','Judging criteria / instructions','Same one-call judge format'],'#fff7ed','#d97706'),
          box(610,385,225,85,['EVALUATE · 9B calls','Score candidate on search','and validation'],'#eff6ff','#0284c7'),
          box(320,385,225,85,['UPDATE PROMPT REPOSITORY','Add evaluated candidate','and its validation results'],'#eff6ff','#0284c7',stacked=True),
          box(20,525,525,65,['FINAL HELD-OUT EVALUATION','Compare validation-selected prompts with original 9B and 120B'],'#dcfce7','#16a34a')]
    for path in ['M265 82 H320','M545 82 H610','M835 82 H998 V200',
                 'M835 250 H885','M998 300 V385','M885 427 H835',
                 'M610 427 H545','M432 385 V130','M545 108 H575 V250 H610',
                 'M432 470 V525']:
        v.append(arrow(path,p))
    v += [label(280,260,'Iterative prompt refinement',13),
          label(723,175,"Parent's search examples and outputs",11)]
    v.append('</svg>')
    return ''.join(v)


def greedy():
    p='greedy-loop';v=[start(p,340,440,'Greedy: refine one current validation winner for 24 sequential proposals')]
    v += [box(40,20,260,65,['PROMPT REPOSITORY','All evaluated prompts retained'],stacked=True),
          box(40,120,260,65,['Choose 1 parent','Highest validation balanced accuracy'],'#ffedd5','#c45a00'),
          box(40,220,260,65,['120B proposes 1 child','Learn from SEARCH feedback'],'#ffedd5','#c45a00',learning=True),
          box(40,320,260,65,['Update prompt repository','Evaluate child; select next parent'])]
    for path in ['M170 85 V120','M170 185 V220','M170 285 V320','M300 352 H325 V52 H300']:
        v.append(arrow(path,p))
    v += [label(170,418,'24 sequential proposals · winner can stay unchanged',11),'</svg>']
    return ''.join(v)


def beam():
    p='beam-loop';v=[start(p,340,440,'Beam-style: six rounds of four proposals using the validated prompt repository')]
    v.append(box(80,15,180,45,['Original prompt']))
    for i in range(4):
        x=10+i*82
        v += [arrow(f'M170 60 V78 H{x+36} V100',p),
              box(x,100,72,40,[f'Child {i+1}'],'#e0f2fe','#0284c7')]
    v += [label(170,92,'Round 1: four siblings',11),
          arrow('M170 140 V175',p),
          box(35,175,270,65,['PROMPT REPOSITORY','Evaluate all; select top 4 parents'],'#e0f2fe','#0284c7',stacked=True)]
    for i in range(4):
        x=10+i*82
        v += [arrow(f'M170 240 V258 H{x+36} V280',p),
              box(x,280,72,40,[f'Parent {i+1}'],'#e0f2fe','#0284c7'),
              arrow(f'M{x+36} 320 V345',p),
              box(x,345,72,40,['1 child'],'#e0f2fe','#0284c7')]
    v += [label(170,273,'Rounds 2–6: one child per active parent',11),
          arrow('M325 365 H334 V208 H305',p),
          label(170,418,'6 × 4 proposals · repository spans all rounds',11),'</svg>']
    return ''.join(v)


def pareto():
    p='pareto-loop';v=[start(p,340,440,'GEPA-style: retain complementary validation successes and sample a parent')]
    v += [label(170,25,'Illustrative validation outcomes, not results',11)]
    for j, x in enumerate([120,175,230,285]):
        v.append(label(x,52,f'Q{j+1}',12))
    for i, bits in enumerate([[True,True,False,False],[False,False,True,True],[True,False,False,False]]):
        y=65+i*50
        v.append(box(15,y,310,40,[], '#f3e8ff' if i<2 else '#f1f5f9', '#9333ea' if i<2 else '#94a3b8',i==2))
        v.append(label(48,y+25,f'P{i+1}',13))
        for x, correct in zip([120,175,230,285],bits):
            v.append(label(x,y+25,'✓' if correct else '×',15,'#166534' if correct else '#64748b'))
    v += [
          label(170,226,'P1 + P2: complementary → eligible parents',11,'#7e22ce'),
          label(170,245,'P3: stays in repository; not sampled',11),
          arrow('M170 255 V275',p),
          box(30,275,280,55,['Sample 1 eligible parent','Weight by shares of per-item wins'],'#f3e8ff','#9333ea'),
          arrow('M170 330 V350',p),
          box(30,350,280,50,['Mutate 1 child → evaluate','Update frontier; repeat'],'#f3e8ff','#9333ea',learning=True),
          label(170,428,'24 sequential proposals · no merge / minibatch gate',11),'</svg>']
    return ''.join(v)


def render():
    return '''<section class="search-visuals"><style>
    .search-visuals .method-grid{display:grid;grid-template-columns:repeat(3,minmax(0,1fr));gap:14px}
    .search-visuals .method-card{border:1px solid #dbe3ef;border-top:4px solid var(--method);border-radius:10px;padding:12px;background:white}
    .search-visuals h3{margin:2px 0 8px;color:var(--method)}
    .search-visuals .loop-scroll{overflow-x:auto;border:1px solid #dbe3ef;border-radius:12px;background:white}
    .search-visuals .loop-scroll svg{min-width:800px;display:block;width:100%;height:auto}
    .search-visuals .method-card svg{display:block;width:100%;height:auto}
    @media(max-width:800px){.search-visuals .method-grid{grid-template-columns:1fr}.search-visuals .method-card svg{max-height:500px}}
    </style><h2>(A) The shared search loop</h2>
    <p><b>Gray:</b> given inputs · <b style="color:#d97706">Orange:</b> learned prompt edits · <b style="color:#0284c7">Blue:</b> judge evaluation · <b style="color:#9333ea">Purple:</b> selection · <b style="color:#16a34a">Green:</b> held-out testing.</p>
    <div class="loop-scroll">'''+general_loop()+'''</div>
    <h2>What changes across the three search methods?</h2>
    <p><b>The parent-selection rule changes.</b> All three share the same original prompts, reflection prompt, data partitions and number of proposals.</p>
    <div class="method-grid"><div class="method-card" style="--method:#c45a00"><h3>(B) Greedy</h3>'''+greedy()+'''</div>
    <div class="method-card" style="--method:#0284c7"><h3>(C) Beam-style</h3>'''+beam()+'''</div>
    <div class="method-card" style="--method:#9333ea"><h3>(D) GEPA-style diversity</h3>'''+pareto()+'''</div></div>
    <p><small>All methods select the final prompt using validation balanced accuracy, then evaluate it on held-out test questions. These are controlled adaptations of the cited methods.</small></p></section>'''
