"""Annotate developmental snapshots and make small prose-spacing repairs.

Does not change scores, URLs, code examples, JavaScript, CSS or SVG. No API calls.
"""
import re,json,html
from html.parser import HTMLParser
from pathlib import Path
H=Path(__file__).parent;R=H.parents[1]/'reports/small-judge-sprint'
class ProseSpacing(HTMLParser):
    def __init__(self):super().__init__(convert_charrefs=False);self.out=[];self.skip=[]
    def handle_starttag(self,tag,attrs):
        self.out.append(self.get_starttag_text())
        if tag in ['code','pre','style','script','svg']:self.skip.append(tag)
    def handle_startendtag(self,tag,attrs):self.out.append(self.get_starttag_text())
    def handle_endtag(self,tag):
        self.out.append('</'+tag+'>')
        if self.skip and self.skip[-1]==tag:self.skip.pop()
    def handle_data(self,s):
        if not self.skip:
            s=re.sub(r'\b([A-Za-z]+)((?:120|20|4)B)\b',r'\1 \2',s)
            s=re.sub(r'\b(at|to|from|by|versus|only|about|around|over|under|of|for|using|needs|is|are|has|with|reaches|costs|retained|between|after|before|and|or|used|leaving|roughly|establish|within|requires|reports|catches|accepts|rejects|across|all|An|an|a|the|then|in|on|were|have|leaves|contains|among|original|overall|Table|Tables|Figure|Figures|Appendix)(?=\d|\$)',r'\1 ',s)
            s=re.sub(r'(?<=[A-Za-z%]),(?=[A-Za-z0-9$])',', ',s)
            s=re.sub(r'(?<=\d)(?=(?:days|years|hours|tokens|calls|groups|fixtures|models|examples|percent|pp)\b)',' ',s)
            s=s.replace('one-sided95%','one-sided 95%')
            s=re.sub(r'\b(ICML|ICLR|ACL|EMNLP|NeurIPS|COLM|TACL)(?=20\d{2}\b)',r'\1 ',s)
            s=re.sub(r'(?<=[A-Za-z])(?=\$\d)',' ',s)
        self.out.append(s)
    def handle_entityref(self,name):self.out.append('&'+name+';')
    def handle_charref(self,name):self.out.append('&#'+name+';')
    def handle_decl(self,decl):self.out.append('<!'+decl+'>')
    def handle_comment(self,data):self.out.append('<!--'+data+'-->')
    def handle_pi(self,data):self.out.append('<?'+data+'>')
archive='<aside data-development-snapshot="true" style="padding:16px;border-left:4px solid #a97821;background:#fff5df;border-radius:8px;margin:18px 0;font-size:14px;line-height:1.6"><b>Development snapshot.</b> These component experiments preceded the final frozen benchmark check. References here to unread tests or pending controls describe that earlier stage. See the <a href="19-reserved-evaluation.html">completed frozen results</a> and <a href="index.html">current synthesis</a> for the final interpretation.</aside>'
count=0
for p in sorted(R.glob('*.html')):
    text=p.read_text();match=re.match(r'(\d+)-',p.name)
    if match and 1<=int(match[1])<=18 and 'data-development-snapshot=' not in text:
        text=re.sub(r'(</h1>)',lambda m:m[1]+archive,text,count=1,flags=re.I)
    # Give every static scientific figure an obvious export/zoom link. Responsive
    # picture blocks mark their image and provide their own link after the block.
    def fullsize(m):
        tag=m[1][:-1]+' data-fullsize-link="true">'
        return tag+'<p style="font-size:13px;margin:4px 0 18px"><a href="'+html.escape(m[2],quote=True)+'">Open full-size figure</a></p>'
    text=re.sub(r'(<img\b(?![^>]*data-fullsize-link)[^>]*\bsrc="(assets/[^\"]+)"[^>]*>)',fullsize,text)
    parser=ProseSpacing();parser.feed(text);parser.close();p.write_text(''.join(parser.out));count+=1
print('Finalized prose and development labels:',count,'HTML reports')
