"""Display actual original prompts with overlays showing mutable boundaries."""
import html


def render(manifest):
    original = manifest['original']
    def editable(text):
        text = html.escape(text)
        for marker in ['[[Correct]]', '[[Incorrect]]']:
            text = text.replace(marker, '<mark class="required-marker">'+marker+'</mark>')
        return '<span class="editable-prompt">'+text+'</span>'
    def fixed(text):
        return '<span class="fixed-prompt">'+html.escape(text)+'</span>'
    blocks = []
    for turn in (1,2):
        xs = [x for x in manifest['parts']['search'] if x['turn']==turn]
        x = min(xs,key=lambda x:sum(len(m['content']) for m in x['conv']))
        p = original[str(turn)]
        conv = x['conv']
        if turn == 1:
            body = p['template'].format(question=conv[0]['content'],answer=conv[1]['content'])
            system = fixed(p['system'])
            user = editable(p['instructions'])+fixed(body)
            note = 'Turn 1: the system message is fixed; only the judging instructions at the start of the user message can evolve.'
        else:
            body = p['template'].format(question_1=conv[0]['content'],answer_1=conv[1]['content'],
                                       question_2=conv[2]['content'],answer_2=conv[3]['content'])
            system = editable(p['system'])
            user = fixed(body)
            note = 'Turn 2: the system judging instructions can evolve; the entire two-turn conversation in the user message stays fixed.'
        block = '<p><b>'+note+'</b></p><p><small>Actual '+html.escape(x['bench'])+' search example with a candidate model response, not an expert reference; displayed with the original baseline instructions. Colors and role labels below are explanatory overlays and are not sent to the model.</small></p>'
        block += '<div class="annotated-message"><div class="role-label">SYSTEM MESSAGE</div><pre>'+system+'</pre></div>'
        block += '<div class="annotated-message"><div class="role-label">USER MESSAGE</div><pre>'+user+'</pre></div>'
        blocks.append(block if turn==1 else '<details><summary>Show the turn-2 example: editable system prompt + fixed full history</summary>'+block+'</details>')
    return '''<section id="prompt-boundaries"><style>
    #prompt-boundaries .annotated-message{border:1px solid #cbd5e1;border-radius:10px;margin:10px 0;overflow:hidden}
    #prompt-boundaries .role-label{padding:8px 12px;background:#f1f5f9;font-size:12px;font-weight:750;letter-spacing:.05em}
    #prompt-boundaries pre{margin:0;padding:14px;white-space:pre-wrap;overflow-wrap:anywhere;font:14px/1.6 ui-monospace,SFMono-Regular,Menlo,monospace;background:white}
    #prompt-boundaries .editable-prompt{background:#ffedd5;color:#7c2d12;box-decoration-break:clone;-webkit-box-decoration-break:clone}
    #prompt-boundaries .fixed-prompt{background:#e0f2fe;color:#0c4a6e;box-decoration-break:clone;-webkit-box-decoration-break:clone}
    #prompt-boundaries .required-marker{background:#ede9fe;color:#5b21b6;font-weight:800}
    </style><h2>Example prompt · what can change?</h2>
    <p><span class="editable-prompt"><b>ORANGE — editable instructions</b></span> · <span class="fixed-prompt"><b>BLUE — fixed template and input</b></span> · <mark class="required-marker">PURPLE — required verdict strings</mark></p>
    <p>Blue content is fixed <b>for the current item across candidate prompts</b>; questions and answers naturally differ between items. Evolution cannot edit the supplied question, answer, conversation history, message roles or input-template delimiters.</p>
    '''+''.join(blocks)+'''
    <p><b>What the code enforces:</b> both editable instruction fields must contain the literal strings <code>[[Correct]]</code> and <code>[[Incorrect]]</code>; each must fit within 6,000 characters. The output parser accepts one recognized verdict marker. Its exact placement at the end is requested in the instructions rather than checked by the parser.</p>
    <p><b>Task requirements:</b> judge correctness, grade only the final answer, and avoid embedding examples. These are instructions to the optimizer, not immutable sentences appended to each evolved prompt. Some structural and copying checks exist; they do not guarantee semantic compliance.</p>
    </section>'''
