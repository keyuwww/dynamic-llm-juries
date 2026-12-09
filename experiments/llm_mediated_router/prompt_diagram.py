"""Annotated excerpts from one actual saved v2 request, with its complete messages."""
import json,re
from html import escape
from pathlib import Path

def render_prompt_diagram():
    out=Path(__file__).resolve().parent/'results/matched_original_prompt_v2'
    manifest=json.loads((out/'manifest.json').read_text());requests=json.loads((out/'requests.json').read_text())
    candidates=[c for c in manifest['cases'] if c['bench']=='judgebench' and c['n_examples']==2]
    case=min(candidates,key=lambda c:len(requests[c['request_hash']]['messages'][1]['content'].split('CURRENT ITEM (no human label supplied)\n')[-1].split('[RESPONSE A]')[0]))
    request=requests[case['request_hash']];system,user=[m['content'] for m in request['messages']]
    current=user.split('CURRENT ITEM (no human label supplied)\n')[-1]
    demo=user.split('Example 1\n',1)[1].split('\nExample 2\n',1)[0]
    def clip(s,n=150):
        s=' '.join(s.strip().split());return s if len(s)<=n else s[:n].rstrip()+' […]'
    def between(s,a,b):return s.split(a,1)[1].split(b,1)[0].strip()
    first_judge=lambda s:re.findall(r'(J[1-8] \| verdict=[AB] \| rationale:.*?)(?=\nJ[1-8] \| verdict=|\nHUMAN PREFERENCE:|\Z)',s,re.S)
    current_q=between(current,'[USER REQUEST]\n','[RESPONSE A]')
    current_a=between(current,'[RESPONSE A]\n','[RESPONSE B]')
    current_b=between(current,'[RESPONSE B]\n','Which response is better?')
    output_line=next(l for l in system.splitlines() if l.startswith('{'))
    schema_entries=re.findall(r'\{"rank":[12],.*?\}',output_line)
    assert len(schema_entries)==2
    schema_excerpt='{"top_three_judges":[\n'+',\n'.join(schema_entries)+',\n[…]\n], […]}'
    demonstrations=user.split('DEVELOPMENT EXAMPLES\n',1)[1].split('CURRENT ITEM (no human label supplied)\n',1)[0]
    examples=re.split(r'Example \d+\n',demonstrations)[1:]
    assert len(examples)==2
    demo_excerpts=[]
    for i,example in enumerate(examples,1):
        labels='\n'.join(l for l in example.splitlines() if l.startswith(('HUMAN PREFERENCE:','Correct-verdict judges:')))
        demo_excerpts.append('Example '+str(i)+'\n[USER REQUEST]\n'+clip(between(example,'[USER REQUEST]\n','[RESPONSE A]'),110)+'\n[RESPONSE A] '+clip(between(example,'[RESPONSE A]\n','[RESPONSE B]'),70)+'\n[RESPONSE B] '+clip(between(example,'[RESPONSE B]\n','Which response is better?'),70)+'\n'+ '\n'.join(clip(j,95) for j in first_judge(example)[:2])+'\n[…]\n'+labels)
    rows=[
      ('SYSTEM',system.splitlines()[0]+'\n'+system.splitlines()[2]+'\n'+schema_excerpt,'Router role + output contract','Select three judges and make a final choice. The JSON example defines the response fields.'),
      ('USER',clip(user.split('A = first presented response;',1)[0],210),'Original-prompt adapter','This introduction also appears in the system message. It preserves the original criteria while replacing the VERDICT-line format with JSON.'),
      ('USER','DEVELOPMENT EXAMPLES\n'+'\n\n'.join(demo_excerpts),'Historical demonstrations × 2','Both actual labeled examples are shown in abbreviated form, with A/B and two cached judge excerpts each. Every full example includes all eight judgments. This entire block is absent at zero-shot.'),
      ('USER','CURRENT ITEM (no human label supplied)\nYou are comparing two AI assistants\' responses to the same user request.\n[USER REQUEST]\n'+current_q+'\n[RESPONSE A]\n'+clip(current_a,95)+'\n[RESPONSE B]\n'+clip(current_b,95),'Current question + candidate answers','The original JudgeBench judging prompt is embedded here. The reference preference is hidden; these are the actual current-item excerpts.'),
      ('USER',clip(between(current,'Which response is better?','CACHED JUDGMENTS'),220),'Original judging criteria','Same benchmark-specific criteria used by the cached single judges. The saved prompt also retains its VERDICT instruction; the adapter overrides only that output format.'),
      ('USER','CACHED JUDGMENTS\n'+'\n'.join(clip(x,160) for x in first_judge(current)[:2])+'\n[…]\nRank three judges and return your own final A/B choice with the required JSON.','Eight current-item judge responses','Two actual judge excerpts are shown; the saved request includes all eight. This block remains present even at zero-shot.')]
    parts=['''<h2>One real router prompt, annotated</h2><p class="muted">JudgeBench · 2 demonstrations · split '''+str(case['seed'])+''' · saved request <code>'''+case['request_hash'][:12]+'''…</code>. Left: actual prompt excerpts; right: what each region does. <code>[…]</code> marks omitted text.</p>
<style>.prompt-annotation{border:1px solid var(--line);border-radius:12px;overflow:hidden;background:white;margin:15px 0}.prompt-row{display:grid;grid-template-columns:minmax(0,2.2fr) minmax(0,1fr);border-bottom:1px solid var(--line)}.prompt-row:last-child{border:0}.prompt-excerpt{padding:12px 16px;background:#f7f9fc;min-width:0;border-left:4px solid #62a093}.prompt-excerpt.system{border-color:#658bda;background:#edf3ff}.prompt-excerpt pre{margin:5px 0 0;font:12px/1.55 ui-monospace,SFMono-Regular,monospace;white-space:pre-wrap;overflow-wrap:anywhere;color:#26364c}.prompt-label{padding:15px;border-left:1px solid var(--line);font-size:13px;align-self:stretch}.prompt-label p{margin:5px 0}.prompt-role{font-size:10px;letter-spacing:.12em;font-weight:800;color:#506681}.prompt-full pre{font:12px/1.6 ui-monospace,monospace;white-space:pre-wrap;overflow-wrap:anywhere;max-height:520px;overflow:auto}@media(max-width:650px){.prompt-row{grid-template-columns:minmax(0,1fr)}.prompt-label{border-left:0;background:#fff}}</style><div class="prompt-annotation">''']
    parts.append('<style>.prompt-user-block{border:2px solid #62a093;border-radius:10px;overflow:hidden;margin:12px}.prompt-user-heading{padding:10px 14px;background:#e7f5ed;color:#245b4a;font-size:12px;font-weight:700}.prompt-user-block .prompt-excerpt{border-left:0}.prompt-user-block .prompt-row{border-bottom:1px dashed #dce4ed}.prompt-user-block .prompt-row:last-child{border-bottom:0}</style>')
    for i,(role,text,title,label) in enumerate(rows):
        if i==1:
            parts.append('<div class="prompt-user-block"><div class="prompt-user-heading">ONE USER MESSAGE — all sections below are sent together, in this order</div>')
        role_heading='<span class="prompt-role">SYSTEM MESSAGE</span>' if role=='SYSTEM' else ''
        parts.append('<div class="prompt-row"><div class="prompt-excerpt '+('system' if role=='SYSTEM' else '')+'">'+role_heading+'<pre>'+escape(text)+'</pre></div><div class="prompt-label"><b>'+escape(title)+'</b><p>'+escape(label)+'</p></div></div>')
    parts.append('</div></div><details class="prompt-full"><summary>Expand the complete saved prompt — both messages, without omissions</summary>')
    for msg in request['messages']:parts.append('<h3>'+escape(msg['role'].upper())+' message</h3><pre>'+escape(msg['content'])+'</pre>')
    parts.append('</details>')
    (out/'illustrated_prompt_example.json').write_text(json.dumps(dict(benchmark=case['bench'],seed=case['seed'],n_examples=case['n_examples'],item_key=case['item_key'],request_hash=case['request_hash'],messages=request['messages']),ensure_ascii=False,indent=2))
    return ''.join(parts)
