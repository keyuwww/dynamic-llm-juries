"""Extract a clear final verdict from analysis-first judge output.

Earlier mentions or revisions are analysis, not competing final decisions.
Never recover a decision from an unfinished response's earlier reasoning.
"""
import re

FINAL=re.compile(r'(?:the\s+)?(?:(?:final\s+)?(?:verdict|judgment|judgement|decision|answer)\s*(?:is\s*)?:?\s*)?\[\[(Correct|Incorrect)\]\][.!]?',re.I)


def parse_final_verdict(text):
    lines=text.strip().splitlines()
    while lines and re.fullmatch(r'`{3,}',lines[-1].strip()):lines.pop()
    if not lines:return dict(valid=False,pred=None,parse_reason='empty_or_missing_final_line')
    last=lines[-1].strip().replace('**','').replace('__','').strip('`\"\' ')
    match=FINAL.fullmatch(last)
    if not match:return dict(valid=False,pred=None,parse_reason='missing_or_ambiguous_final_verdict')
    return dict(valid=True,pred=int(match.group(1).lower()=='correct'),parse_reason='clear_final_verdict')
