"""Check local report navigation, images, fragments and obvious leaked URL signatures."""
import json,re,datetime
from pathlib import Path
from urllib.parse import urlsplit,unquote
from lxml import html
H=Path(__file__).parent;R=(H.parents[1]/'reports/small-judge-sprint').resolve();O=H/'qa';O.mkdir(exist_ok=True)
pages=sorted(R.glob('*.html'));trees={p:html.fromstring(p.read_text()) for p in pages};fail=[];checked=0;external=set()
for p,root in trees.items():
    if not root.xpath('//h1'):fail.append(dict(page=p.name,issue='Missing headline'))
    if not root.xpath('//title'):fail.append(dict(page=p.name,issue='Missing title'))
    for element,attribute in [('a','href'),('img','src'),('source','srcset')]:
        for node in root.xpath('//'+element+'[@'+attribute+']'):
            value=node.get(attribute);u=urlsplit(value)
            if u.scheme in ['http','https']:external.add(value);continue
            if u.scheme in ['data','mailto','tel']:continue
            if u.scheme:fail.append(dict(page=p.name,issue='Unexpected link scheme',href=value));continue
            target=(p.parent/unquote(u.path)).resolve() if u.path else p
            checked+=1
            if not target.is_file():fail.append(dict(page=p.name,issue='Missing local target',href=value));continue
            if u.fragment and target.suffix=='.html':
                other=trees.get(target)
                if other is None:other=html.fromstring(target.read_text())
                if not other.xpath('//*[@id=$id]',id=unquote(u.fragment)):fail.append(dict(page=p.name,issue='Missing fragment',href=value))
    text=p.read_text()
    if re.search(r'X-Amz-Signature=|X-Goog-Signature=|Authorization:\s*Bearer\s+[^<\s]+',text,re.I):fail.append(dict(page=p.name,issue='Potential credential-bearing URL/header'))
result=dict(asof_utc=datetime.datetime.now(datetime.timezone.utc).isoformat(),pages=len(pages),local_targets_checked=checked,distinct_external_urls=len(external),failures=fail,scope='Offline local-link/asset/fragment check; not an external-link availability or security certification')
(O/'link_audit.json').write_text(json.dumps(result,indent=2));print(json.dumps(result,indent=2))
if fail:raise SystemExit(1)
