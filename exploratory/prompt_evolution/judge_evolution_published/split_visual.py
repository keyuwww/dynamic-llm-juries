"""Compact question-level split illustration derived from the frozen manifest."""
from html import escape

PHASES = [('search','Search / feedback','#475569'),
          ('validation','Validation / selection','#7c3aed'),
          ('test','Held-out test','#15803d'),
          ('unused','Unused','#e2e8f0')]


def render(manifest):
    v=['<section id="dataset-split-visual"><h2>How the questions are split</h2>',
       '<p><b>One question = one target conversation turn.</b> Validation is the selection set. All responses and both turns from a source conversation stay in one partition.</p>',
       '<div style="overflow-x:auto"><svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 1140 275" role="img" aria-label="Question counts and percentages in search, validation, test and unused partitions" style="min-width:800px;width:100%;height:auto;font-family:system-ui,sans-serif"><title>Question allocation by benchmark, including unused eligible questions</title>']
    for i,(phase,label,color) in enumerate(PHASES):
        x=160+i*245
        v.append(f'<rect x="{x}" y="12" width="13" height="13" rx="2" fill="{color}"/><text x="{x+20}" y="24" font-size="13" fill="#334155">{escape(label)}</text>')
    for j,(bench,title) in enumerate([('bff','BFF-Bench'),('mtb','Corrected MT-Bench')]):
        counts={p:len({(r['qid'],r['turn']) for r in manifest['parts'][p] if r['bench']==bench}) for p,_,_ in PHASES}
        total=sum(counts.values())
        assert total>0
        y=60+j*115
        v.append(f'<text x="15" y="{y+15}" font-size="14" font-weight="750" fill="#1e293b">{title}</text><text x="15" y="{y+36}" font-size="12" fill="#64748b">{total} eligible questions</text>')
        left=185
        for phase,label,color in PHASES:
            n=counts[phase];pct=100*n/total;width=930*n/total
            v.append(f'<rect x="{left}" y="{y}" width="{width}" height="43" fill="{color}" stroke="white" stroke-width="2"><title>{escape(label)}: {n} questions ({pct:.1f}%)</title></rect>')
            text=f'{n} · {pct:.1f}%' if width>=100 else str(n)
            v.append(f'<text x="{left+width/2}" y="{y+27}" text-anchor="middle" font-size="13" font-weight="700" fill="{"#334155" if phase=="unused" else "white"}">{text}</text>')
            left+=width
        # Full labels remain legible even where a small segment fits only its count.
        for i,(phase,label,color) in enumerate(PHASES):
            v.append(f'<text x="{185+i*235}" y="{y+68}" font-size="12" fill="#475569">{escape(label)}: {counts[phase]} ({100*counts[phase]/total:.1f}%)</text>')
    v.append('</svg></div><p><small>Percentages use all eligible question turns, including unused questions: <b>158 BFF</b> and <b>40 corrected MT-Bench</b>. BFF has 160 raw question turns; 158 remain represented after filtering and source-ID checks. Question counts differ from response counts because several models answer each question.</small></p></section>')
    return ''.join(v)
