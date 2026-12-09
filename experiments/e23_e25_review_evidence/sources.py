"""Fetch official release assets as data. No submitted code is executed by the controller."""
import ast,gzip,hashlib,io,json,re,sys,warnings,zipfile
from pathlib import Path
from urllib.request import urlopen
HERE=Path(__file__).resolve().parent
CACHE=Path('/private/tmp/e24_sources')
DATA={'mbpp':('mbppplus_release','v0.2.0','MbppPlus','v0.2.0'),'human':('humanevalplus_release','v0.1.10','HumanEvalPlus','v0.1.0')}
MODELS=['codegen-2b','codegen-6b','codet5p-2b','codet5p-6b','mistral-7b','starcoder','wizardcoder-15b','gpt-4-1106-preview','code-llama-13b','code-llama-34b','gpt-3.5-turbo','zephyr-7b','chatgpt','gptneo-2b','santacoder','stablelm-7b']
ALLOWED={'math','re','collections','itertools','functools','typing','string','heapq','bisect','fractions','statistics','copy','operator','numbers','decimal'}
BAD={'open','eval','exec','compile','globals','locals','vars','getattr','setattr','delattr','input','breakpoint','help','dir','memoryview','exit','quit','print','type','super'}
SPECIAL={'are_equivalent','sum_div','surface_Area','digit_distance_nums','similar_elements','find_char_long','common_in_nested_lists','extract_singly','larg_nnum','intersection_array','find_dissimilar','Diff','check_str','text_match_three','text_starta_endb','find_zero'}
def digest(x):return hashlib.sha256(x.encode()).hexdigest()
def key(x):return digest('E24-fixed-v1|'+x)
def safe(code):
    if len(code)>5500:return False
    try:
        with warnings.catch_warnings():
            warnings.simplefilter('ignore');tree=ast.parse(code)
    except (ValueError,SyntaxError):return False
    for n in ast.walk(tree):
        if isinstance(n,ast.Import) and any(a.name not in ALLOWED for a in n.names):return False
        if isinstance(n,ast.ImportFrom) and (n.module not in ALLOWED or n.level):return False
        if isinstance(n,(ast.ClassDef,ast.Global,ast.Nonlocal,ast.AsyncFunctionDef)):return False
        if isinstance(n,ast.Name) and (n.id in BAD or n.id.startswith('__')):return False
        if isinstance(n,ast.Attribute) and n.attr.startswith('_'):return False
        if isinstance(n,ast.Constant) and isinstance(n.value,str) and '__' in n.value:return False
    return any(isinstance(n,ast.FunctionDef) for n in tree.body)
def fetch(name,url,records):
    dest=CACHE/name
    if not dest.exists():dest.write_bytes(urlopen(url,timeout=60).read())
    content=dest.read_bytes();records.append(dict(name=name,url=url,sha256=hashlib.sha256(content).hexdigest(),bytes=len(content)))
    return content
def main(bench):
    CACHE.mkdir(exist_ok=True);records=[];repo,rev,suite,subrev=DATA[bench]
    base='https://github.com/evalplus/'
    tasks=[json.loads(l) for l in gzip.decompress(fetch(suite+'.gz',base+repo+'/releases/download/'+rev+'/'+suite+'-NoExtreme.jsonl.gz',records)).splitlines()]
    exclude=set()
    if bench=='mbpp':
        git='26d6d00bb1fd0fa37f39c99d5290da67891d1c5e'
        src=fetch('mbpp-input-types.py','https://raw.githubusercontent.com/evalplus/evalplus/'+git+'/evalplus/data/mbpp.py',records)
        assert hashlib.sha256(src).hexdigest()=='186e09b7b14dcf12ed259dfca1d6644a1c266c1bbac41c917fd3c0449a734b24'
        func=next(n for n in ast.parse(src).body if isinstance(n,ast.FunctionDef) and n.name=='mbpp_deserialize_inputs')
        for node in ast.walk(func):
            if isinstance(node,ast.Compare) and isinstance(node.left,ast.Name) and node.left.id=='task_id':
                for opt in node.comparators:exclude.update(n.value for n in ast.walk(opt) if isinstance(n,ast.Constant) and isinstance(n.value,int))
    assets=json.loads(fetch('evalplus-'+subrev+'.json','https://api.github.com/repos/evalplus/evalplus/releases/tags/'+subrev,records))['assets']
    programs={}
    for model in MODELS:
        asset=next((a for a in assets if re.fullmatch(re.escape(model)+r'_temp_0(?:\.0)?\.zip',a['name'])),None)
        if not asset:continue
        blob=fetch(bench+'-'+asset['name'],asset['browser_download_url'],records)
        with zipfile.ZipFile(io.BytesIO(blob)) as z:
            for n in z.namelist():
                m=re.search(r'/(Mbpp|HumanEval)_(\d+)/0\.py$',n)
                if m:
                    code=z.read(n).decode('utf-8','replace').strip()
                    if safe(code):programs.setdefault('/'.join(m.groups()),{})[model]=code
    rows=[];screen={}
    for t in tasks:
        id=t['task_id'];entry=t['entry_point'];f=t['canonical_solution']
        reference=t['prompt']+f if bench=='human' else f
        spec=t['prompt']
        cand=programs.get(id,{})
        def distinct(args):return json.dumps(args,sort_keys=True,ensure_ascii=False)
        base_inputs={distinct(a) for a in t['base_input']}
        valid={distinct(a) for a in t['plus_input'] if len(distinct(a))<=520 and distinct(a) not in base_inputs}
        ordered=sorted(valid,key=lambda a:key(id+'|'+a))
        if int(id.split('/')[1]) in exclude or entry in SPECIAL or t['atol']!=0:reason='special input or scoring'
        elif not safe(reference):reason='unsupported reference'
        elif len(cand)<2:reason='fewer than two supported submitted programs'
        elif len(ordered)<14:reason='fewer than fourteen distinct bounded expanded inputs'
        else:
            rows.append(dict(id=id,spec=spec,entry=entry,ref=reference,candidates=cand,
                probes=[json.loads(a) for a in ordered[:8]],hidden=[json.loads(a) for a in ordered[8:24]]));continue
        screen[reason]=screen.get(reason,0)+1
    (HERE/(bench+'-source-inputs.json.gz')).write_bytes(gzip.compress(json.dumps(rows,sort_keys=True).encode(),mtime=0))
    info=dict(benchmark=bench,source_tasks=len(tasks),eligible_before_execution=len(rows),reasons=screen,assets=records)
    (HERE/(bench+'-sources.json')).write_text(json.dumps(info,indent=2));print(bench,len(rows),'functions,',sum(len(t['candidates']) for t in rows),'programs',screen)
if __name__=='__main__':main(sys.argv[1])
