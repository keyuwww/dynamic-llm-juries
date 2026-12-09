import pathlib,json,sqlite3,zlib,re,collections
p=pathlib.Path('experiments/judge_evolution_published/results/train_fit_rewardbench_v2');db=sqlite3.connect('file:'+str(p/'cache.sqlite')+'?mode=ro',uri=True);cache={};patterns=collections.Counter();rowsout=[]
def parse(h):
 if h not in cache:
  rr=json.loads(zlib.decompress(db.execute('select payload from calls where hash=?',(h,)).fetchone()[0]));txt=rr['response']['outputs'][0]['text'];v=re.findall(r'\[\[(Correct|Incorrect)\]\]',txt,re.I);v=[int(x.lower()=='correct') for x in v];typ='missing' if not v else 'conflicting' if len(set(v))>1 else 'duplicate_same';cache[h]=(typ,v[-1] if v else None,v[0] if v and len(set(v))==1 else None,txt)
 return cache[h]
def score(rr,k):return sum(sum(x[k] for x in rr if x['gold']==g)/sum(x['gold']==g for x in rr) for g in (0,1))/2
for f in sorted((p/'searches').glob('bff__*.json')):
 s=json.loads(f.read_text())
 for c in s['candidates']:
  rr=json.loads((p/'evaluations'/s['run']/(c['id']+'_train_qwen3.5-9b.json')).read_text())
  cc=collections.Counter()
  for x in rr:
   x['last_correct']=x['same_correct']=x['correct']
   if not x['valid']:
    typ,last,same,txt=parse(x['hash']);cc[typ]+=1;x['last_correct']=last is not None and last==x['gold'];x['same_correct']=same is not None and same==x['gold']
  rowsout.append(dict(run=s['run'],candidate=c['id'],strict=score(rr,'correct'),last=score(rr,'last_correct'),consistent=score(rr,'same_correct'),invalid_types=dict(cc)))
for mode in ('strict','consistent','last'):
 delta=[]
 for run in sorted({x['run'] for x in rowsout}):
  xs=[x for x in rowsout if x['run']==run];root=next(x for x in xs if x['candidate']=='original');delta.extend(x[mode]-root[mode] for x in xs if x['candidate']!='original')
 print(mode,'better',sum(x>1e-9 for x in delta),'best pp',100*max(delta),'worst pp',100*min(delta))
for typ in ('original','evolved'):
 count=collections.Counter()
 for x in rowsout:
  if (x['candidate']=='original')==(typ=='original'):count.update(x['invalid_types'])
 print(typ,count)
(p/'qualitative_v1'/'bff_parser_sensitivity.json').write_text(json.dumps(rowsout,indent=2))
(p/'qualitative_v1'/'invalid_output_examples.json').write_text(json.dumps([dict(hash=k,type=v[0],text=v[3]) for k,v in list(cache.items())[:24]],indent=2))
