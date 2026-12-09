"""Minimal, backwards-compatible repair of multiple-marker rejection.

Keep every previously valid single-marker prediction. For multiple mentions,
accept a unique terminal verdict on the final line, not an earlier thought.
"""
import re

MARKER=re.compile(r'\[\[(Correct|Incorrect)\]\]',re.I)


def parse_final_verdict(text):
    markers=MARKER.findall(text)
    if len(markers)==1:
        return dict(valid=True,pred=int(markers[0].lower()=='correct'),parse_reason='legacy_unique_marker_unchanged')
    lines=text.strip().splitlines()
    while lines and re.fullmatch(r'`{3,}',lines[-1].strip()):lines.pop()
    if not lines:return dict(valid=False,pred=None,parse_reason='empty_or_missing_final_line')
    last=lines[-1].strip().replace('**','').replace('__','').strip('`\"\' ')
    final=list(MARKER.finditer(last))
    if len(final)!=1:return dict(valid=False,pred=None,parse_reason='missing_or_ambiguous_final_verdict')
    match=final[0]
    suffix=last[match.end():].strip(' .!`\"\' ')
    prefix=last[:match.start()]
    if suffix or re.search(r'\b(?:if|either)\b|\bfor example\b|\be\.g\.',prefix,re.I):
        return dict(valid=False,pred=None,parse_reason='missing_or_ambiguous_final_verdict')
    return dict(valid=True,pred=int(match.group(1).lower()=='correct'),parse_reason='clear_terminal_marker_after_multiple_mentions')
