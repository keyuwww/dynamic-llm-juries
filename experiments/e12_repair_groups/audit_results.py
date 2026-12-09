"""Independent split, selection, score, throughput and ledger checks."""
from collections import Counter,defaultdict
import hashlib,json,re,sqlite3,zlib
from pathlib import Path
from statistics import mean
import numpy as np
from report import D,HERE,load,rho
def norm(s):return re.sub(r'\W','',s.casefold())
def main():
    m=load(D/'manifest.json');audit={};stats=defaultdict(Counter);db=sqlite3.connect(D/'cache.sqlite')
    assert not db.execute("select count(*) from requests where state!='complete'").fetchone()[0]
    for task,docs in m['data'].items():
        assert hashlib.sha256((HERE/(task+'.json')).read_bytes()).hexdigest()==m['source_sha256'][task]
        visits=Counter()
        for fold in range(3):
            sp=m['plans'][f'{task}-{fold}'];visits.update(sp['test'])
            for field in ('context','reply'):
                partitions=[]
                for ids in sp.values():
                    texts={norm(docs[d]['context']) for d in ids} if field=='context' else {norm(r['text']) for d in ids for r in docs[d]['replies']}
                    partitions.append(texts)
                assert sum(map(len,partitions))==len(set.union(*partitions))
        assert set(visits)==set(docs) and set(visits.values())=={1}
        audit[task]=dict(contexts=len(docs),unique_replies=4*len(docs),outer_test_visits=1)
    for root in [D,*sorted(D.glob('seed-*'))]:
        if not root.is_dir() or not (root/'completion.json').exists():continue
        files=[root/d/'freeze.json' for d in m['plans']]
        assert max(p.stat().st_mtime for p in files)<=min((p.parent/'test.json').stat().st_mtime for p in files)
        for slug,sp in m['plans'].items():
            fr=load(root/slug/'freeze.json'); docs=m['data'][slug.split('-')[0]]
            for arm in fr['arms'].values():
                shown=[r[k] for r in arm['rounds'] for k in ('anchor','partner')]
                assert len(set(shown))==4 and set(shown)<=set(sp['train'])
                for panel,val in zip(arm['dev'],arm['dev_rho']):
                    actual=mean(rho([r['gold'] for r in docs[d]['replies']],panel['scores'][d]) for d in sp['dev'])
                    assert abs(actual-val)<1e-9
                assert int(np.argmax(arm['dev_rho']))==arm['selected']
    if (D/'scoped/completion.json').exists():
        assert max(p.stat().st_mtime for p in (D/'scoped').glob('*/freeze.json'))<=min(p.stat().st_mtime for p in (D/'scoped').glob('*/test.json'))
        for slug,sp in m['plans'].items():
            f=load(D/'scoped'/slug/'freeze.json')
            assert all(x['d'] in sp['train'] for x in f['examples'].values())
    for taskpath in (D/'ties').iterdir():
        if not taskpath.is_dir() or not (taskpath/'complete.json').exists():continue
        assert max(p.stat().st_mtime for p in taskpath.glob('*-freeze.json'))<=min(p.stat().st_mtime for p in taskpath.glob('*-test.json'))
    if (D/'external/completion.json').exists():
        external=load(D/'external/manifest.json');docs=external['data'];seen=Counter()
        assert external['sha256']==hashlib.sha256((HERE/'webnlg.csv').read_bytes()).hexdigest()
        for split in external['plans'].values():
            seen.update(split['test'])
            for key in ('category','source','texts'):
                sets=[]
                for ids in split.values():
                    if key=='texts':st={norm(x) for d in ids for x in docs[d][key]}
                    else:st={norm(docs[d][key]) for d in ids}
                    sets.append(st)
                assert sum(map(len,sets))==len(set.union(*sets))
        assert set(seen)==set(docs) and set(seen.values())=={1}
        audit['webnlg']=dict(sources=len(seen),categories=len({x['category'] for x in docs.values()}),category_overlap_across_partitions=0)
    if (D/'case-memory/completion.json').exists():
        for s in load(D/'case-memory/completion.json')['decisions']:
            if not s['admitted']:continue
            folder=D/'case-memory'/s['task'];splits=external['plans'] if s['task']=='webnlg' else m['plans']
            assert max(p.stat().st_mtime for p in folder.glob('*-freeze.json'))<=min(p.stat().st_mtime for p in folder.glob('*-test.json'))
            for p in folder.glob('*-freeze.json'):
                slug=p.name.removesuffix('-freeze.json');w=load(p)['witness']
                if w:assert w['d'] in splits[slug]['train']
    for paid,cost,payload in db.execute('select charged,cost,payload from calls'):
        rec=json.loads(zlib.decompress(payload));g=stats[rec['meta']['phase']]
        if paid:g.update(calls=1,cost=cost,input_tokens=rec['response']['n_in'],output_tokens=rec['response']['n_out'])
        raw=rec['response']['outputs'][0]['text'].strip()
        phase=rec['meta']['phase']
        if phase=='e16-judge' or (phase.startswith('e15-') and phase!='e15-lesson'):
            g['unparsed']+=not bool(re.fullmatch(r'(?:answer\s*:\s*)?[AB][.!]?',raw.strip('*').strip(),re.I))
        elif phase in ('webnlg-original','train-probe','dev','test','e13-discovery','e13-dev','e13-test','e13-witness'):
            g['unparsed']+=not bool(re.fullmatch(r'(?:score\s*:\s*)?[1-5](?:\.0)?[.!]?',raw,re.I))
    cost=sum(v['cost'] for v in stats.values());calls=sum(v['calls'] for v in stats.values())
    ext=D/'external/completion.json'
    final=D/'case-memory/completion.json'
    assert (D/'procedure/freeze.json').stat().st_mtime < (D/'procedure/observations.json').stat().st_mtime
    assert set(load(D/'procedure/hanna.json')['data'])==set(load(D/'procedure/observations.json')['base'])
    for st in load(D/'stopping/completion.json')['decisions']:
        if st['admitted']:assert (D/'stopping/freeze.json').stat().st_mtime<(D/'stopping'/(st['aspect']+'.json')).stat().st_mtime
    expert=D/'stopping/completion.json'
    expected=load(expert if expert.exists() else final if final.exists() else ext if ext.exists() else D/'ties/completion.json');assert abs(expected['total_cost']-cost)<1e-6 and calls==expected['calls']
    audit.update(ledger=dict(stats),cumulative_cost=13.956403779+cost,new_cost=cost,calls=calls,elapsed_minutes=(expected['finished']-1794814800)/60)
    (D/'audit.json').write_text(json.dumps(audit,indent=2))
if __name__=='__main__':main()
