"""Attach the verified short findings to the HTML report, index and evolution map."""
from html import escape
from report import D,HERE,REPORT,load
MAP=REPORT.parent/'evolution-taxonomy.html'
INDEX=REPORT.parent/'index.html'
def main():
    s=load(HERE/'findings.json');audit=load(D/'audit.json');h=REPORT.read_text()
    for key in ('E12','E13','E14','E15'):
        h=h.replace('<h2>'+key+' ·','<h2 id="'+key+'">'+key+' ·',1)
    pos=h.index('<p class="box">')
    overview=(HERE.parent/'e19_benchmark_scorecard'/'research-path.html').read_text()
    h=h.replace('E12–13 · How should a judge learn from two mistakes?', 'Judge evolution · From rubric edits to selective review')
    h=h.replace('<h1>How should a judge learn from two mistakes?</h1>', '<h1>How can a small judge improve on new questions?</h1>')
    overview+='<p class="small">'+' · '.join('<a href="#'+k+'">'+escape(k+' '+a['short'])+'</a>' for k,a in s['studies'].items())+'</p>'
    raw=load(D/'expert/analysis.json')
    colors={'original':'#586870','fixed':'#09766d','evolved':'#a0471c','expert':'#66489c'}
    overview+='<h2>Where did the improvement come from?</h2><p class="small">'+ ' · '.join(f'<b style="color:{c}">{name}</b>' for (key,c),name in zip(colors.items(),['Original 9B','Fixed tie-break','Evolved tie-break','Original 120B']))+'</p><svg style="max-width:800px" viewBox="0 0 680 204" role="img" aria-label="Held-out Spearman correlations from zero to one">'
    for i,(key,name) in enumerate([('tc','Topical-Chat'),('pc','PersonaChat'),('webnlg','WebNLG'),('newsroom','NewsRoom'),('summeval','SummEval')]):
        y=16+i*34
        overview+=f'<text x="0" y="{y+4}">{name}</text><path d="M130 {y}h500" stroke="#d9dfdf"/>'
        for j,(method,color) in enumerate(colors.items()):
            val=raw[key]['means'][method];overview+=f'<circle cx="{130+500*val:.2f}" cy="{y+(j-1.5)*3:.1f}" r="4.5" fill="{color}"><title>{name}: {method} {val:.3f}</title></circle>'
    overview+='<text x="126" y="190">0</text><text x="364" y="190">0.5</text><text x="622" y="190">1.0</text></svg><p class="small">Higher means closer agreement with people. Exact estimates and paired intervals appear below.</p>'
    if '<a href="#E12">E12' not in h:h=h[:pos]+overview+h[pos:]
    e19=HERE.parent/'e19_benchmark_scorecard'/'overview.html'
    if e19.exists() and 'id="E19"' not in h:
        h=h.replace('<h2>Where did the improvement come from?',e19.read_text()+'<h2>Where did the improvement come from?',1)
    footer=f'<p class="small">Scoring time {audit["elapsed_minutes"]:.0f} minutes of five hours. <a href="../experiments/e12_repair_groups/results/audit.json">Independent checks, parsing and ledger</a> · <a href="../experiments/e12_repair_groups/DECISIONS.md">Reasoning and decisions</a></p>'
    h=h.replace('</main>',footer+'</main>');REPORT.write_text(h)
    tagmap={'dialogue':('b-dialog','USR dialogue'),'news':('b-rel','NewsRoom'),'sum':('b-coh','SummEval'),'web':('b-data','WebNLG'),'story':('b-story','HANNA stories')}
    def tags(labels):
        return ''.join(f'<span class="{tagmap[k][0]}">{tagmap[k][1]}</span>' for k in labels)
    cards='';entries=''
    for k,a in s['studies'].items():
        link=REPORT.name+'#'+k
        cards+=f'<article id="{k}" class="card"><div class="inside"><div class="head"><a class="ref" href="{link}">{a["emoji"]} {k}</a><div class="tags">{tags(a["tags"])}</div></div><h2>{escape(a["question"])}</h2><p class="condition">{escape(a["setup"])}</p></div><div class="take"><small>Takeaway</small>{escape(a["take"])}</div></article>'
        entries+=f'<article id="{k}"><h3>{a["emoji"]} {k} · {escape(a["short"])}</h3><p>{escape(a["take"])}</p><a href="{link}">Results</a> · <a href="../experiments/e12_repair_groups/{a["protocol"]}">Frozen plan</a></article>'
    page=MAP.read_text()
    if 'id="E12"' not in page:
        page=page.replace('.tags .b-rel{','.tags .b-dialog{background:#513a86;color:white}.tags .b-data{background:#743c06;color:white}.tags .b-story{background:#f6c4a6;color:#662602}.tags .b-rel{',1)
        page=page.replace('Summary relevance</span></div><article','Summary relevance</span><span class="b-dialog">Dialogue quality</span><span class="b-data">Data-to-text fidelity</span><span class="b-story">Story evaluation</span></div><article',1)
        page=page.replace('<details><summary>Other tests','<div class="arrow">↓</div><div class="branches">'+cards+'</div><details><summary>Other tests',1)
        MAP.write_text(page)
    page=INDEX.read_text()
    if 'id="E12"' not in page:
        pos=page.index('</article>',page.index('<article id="E11">'))+len('</article>')
        INDEX.write_text(page[:pos]+entries+page[pos:])
if __name__=='__main__':main()
